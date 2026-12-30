"""The value plan: what the approved light looks like, in numbers, so later rounds cannot lose it unnoticed.

  python plan.py PROJECT make out/rough.png [--reference assets/reference.png] --source x,y --bands sky,clouds,...
         --region NAME=ROLE:x0,y0,x1,y1 [...]          write plan.json from the approved comp
  python plan.py PROJECT accept REGION VALUE "why"     record a deliberate change of target
  python plan.py PROJECT show

ROLE is key (the light source), opening (the bright area round it), or watch (faces, midground, frame, corners, type).
key and opening count as drift; watch regions are reported. Targets come from the reference if there is one.
If the reference has that region elsewhere, add @x0,y0,x1,y1 for its place there. Boxes are in 2400-wide pixels.
"""
import argparse, datetime, json, os
import cv2
import numpy as np
from measure import lab, read, region

ROLES = ("key", "opening", "watch")


def load(project, name, default=None):
    p = os.path.join(project, name)
    if not os.path.exists(p):
        if default is None:
            raise SystemExit(f"{p} does not exist")
        return default
    with open(p) as f:
        return json.load(f)


def store(project, name, data):
    p = os.path.join(project, name)
    with open(p + ".tmp", "w") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(p + ".tmp", p)


def values(im, boxes):
    """L* and chroma of each box, plus the whole picture's mean, contrast (5th to 95th percentile) and bright share."""
    a = lab(im)
    L, C = a[..., 0], np.hypot(a[..., 1], a[..., 2])
    lo, hi = np.percentile(L, [5, 95])
    r = {"whole": {"L": L.mean(), "chroma": C.mean()}, "contrast": {"L": hi - lo}, "bright_pct": {"L": (L > 75).mean() * 100}}
    for k, b in boxes.items():
        r[k] = {"L": region(L, b).mean(), "chroma": region(C, b).mean()}
    return {k: {q: round(float(x), 1) for q, x in v.items()} for k, v in r.items()}


def parse_region(t):
    name, rest = t.split("=", 1)
    role, boxes = rest.split(":", 1)
    if role not in ROLES:
        raise SystemExit(f"{name}: role must be one of {', '.join(ROLES)}")
    b = [[int(v) for v in q.split(",")] for q in boxes.split("@")]
    if any(len(q) != 4 or q[2] <= q[0] or q[3] <= q[1] for q in b):
        raise SystemExit(f"{name}: a box is x0,y0,x1,y1")
    return name, role, b[0], b[-1]


def make(project, comp, regions, source, bands, reference=None, limit=5):
    if not any(r[1] == "key" for r in regions):
        raise SystemExit("the plan needs one region with the role key: the light source")
    now = values(read(os.path.join(project, comp)), {n: b for n, _, b, _ in regions})
    ref = values(read(os.path.join(project, reference)), {n: b for n, _, _, b in regions}) if reference else now
    p = {"approved_comp": comp, "reference": reference, "limit_L": limit, "light_source": {"at": source}, "depth_bands": bands,
         "whole": {"target": ref["whole"], "comp": now["whole"]}, "contrast": {"target": ref["contrast"], "comp": now["contrast"]},
         "bright_pct": {"target": ref["bright_pct"], "comp": now["bright_pct"]},
         "regions": {n: {"role": role, "box": b, "target": ref[n], "comp": now[n]} for n, role, b, _ in regions}, "accepted": []}
    store(project, "plan.json", p)
    return p


def accept(project, name, value, why):
    p = load(project, "plan.json")
    t = p["regions"].get(name) or (p.get(name) if name in ("whole", "contrast", "bright_pct") else None)
    if t is None:
        raise SystemExit(f"no region called {name}")
    if len(why.split()) < 4:
        raise SystemExit("say why the new value is better, in a sentence")
    p["accepted"].append({"region": name, "from": t["target"]["L"], "to": value, "why": why, "on": datetime.date.today().isoformat()})
    t["target"]["L"], t["accepted"] = value, True
    store(project, "plan.json", p)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    s = ap.add_subparsers(dest="c", required=True)
    m = s.add_parser("make"); m.add_argument("comp"); m.add_argument("--reference"); m.add_argument("--region", action="append", required=True)
    m.add_argument("--source", required=True); m.add_argument("--bands", required=True); m.add_argument("--limit", type=float, default=5)
    m = s.add_parser("accept"); m.add_argument("region"); m.add_argument("value", type=float); m.add_argument("why")
    s.add_parser("show")
    a = ap.parse_args()
    if a.c == "make":
        make(a.project, a.comp, [parse_region(r) for r in a.region], [int(v) for v in a.source.split(",")], a.bands.split(","), a.reference, a.limit)
    elif a.c == "accept":
        accept(a.project, a.region, a.value, a.why)
    p = load(a.project, "plan.json")
    for n, r in [("whole", p["whole"]), ("contrast", p["contrast"]), *p["regions"].items()]:
        print(f'{n:12}{r.get("role", "key"):9}target L* {r["target"]["L"]:5.1f}   approved comp {r["comp"]["L"]:5.1f}')
