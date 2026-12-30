"""Prepare what the critics may see: pictures only, no reasons.

  python critics.py PROJECT packet RENDER.png                 work/critics/NAME/: whole, thumb, grey, crops with source, approved
  python critics.py PROJECT ab OLD.png NEW.png [--box ...]    two sheets, sides swapped the second time; key.json is for you only
  python critics.py PROJECT look RENDER.png x0,y0,x1,y1       that place at 100 % (canvas pixels, or fractions below 1)
  python critics.py PROJECT verdict first.json second.json    A/B answers of both sheets -> new, old or tie
"""
import argparse, json, os, random, shutil
import cv2
import numpy as np
from measure import read
from plan import load


def fit(i, w, h, bg=128):
    k = min(w / i.shape[1], h / i.shape[0], 2); i = cv2.resize(i, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC); o = np.full((h, w, 3), bg, "u1"); y, x = (h - i.shape[0]) // 2, (w - i.shape[1]) // 2; o[y:y + i.shape[0], x:x + i.shape[1]] = i; return o


def flat(p):
    i = cv2.imread(p, -1); return i[..., :3] if i.ndim == 3 else cv2.cvtColor(i, cv2.COLOR_GRAY2BGR)


def packet(P, f):
    im = read(f); n = os.path.splitext(os.path.basename(f))[0]; D = os.path.join(P, "work/critics", n); shutil.rmtree(D, ignore_errors=True); os.makedirs(D + "/crops"); W = lambda p, i: cv2.imwrite(os.path.join(D, p), i); r = lambda i, w: cv2.resize(i, (w, round(i.shape[0] * w / i.shape[1])), interpolation=cv2.INTER_AREA)
    W("whole.png", r(im, min(1500, im.shape[1]))); W("thumb.png", r(im, 300)); W("grey.png", cv2.cvtColor(r(im, 800), cv2.COLOR_BGR2GRAY))
    plan = load(P, "plan.json") if os.path.exists(os.path.join(P, "plan.json")) else {}; a = plan.get("approved_comp")
    if isinstance(a, str) and os.path.exists(os.path.join(P, a)): W("approved.png", r(read(os.path.join(P, a)), 1200))
    import comp
    c = comp.Comp(P); k = im.shape[1] / c.s.W; above = np.zeros((c.s.H, c.s.W), "u1"); i = 0
    for e in reversed(c.s.el):
        a = cv2.imread(os.path.join(c.p, os.path.expanduser(e["file"])), -1)[..., 3]; v = (a > 60) & (above < 200); above = np.maximum(above, a)
        if e.get("group") in ("clouds", "effects", "sky") or v.sum() < 2000: continue
        y, x = np.nonzero(v); p = 40; x0, x1, y0, y1 = max(x.min() - p, 0), min(x.max() + p, c.s.W), max(y.min() - p, 0), min(y.max() + p, c.s.H); crop = im[int(y0 * k):int(y1 * k), int(x0 * k):int(x1 * k)]
        src = e.get("photo"); s = flat(os.path.join(P, src)) if src and os.path.exists(os.path.join(P, src)) else None
        if s is not None and e.get("photo_box"): b = e["photo_box"]; s = s[b[1]:b[3], b[0]:b[2]]
        o = [fit(crop, 1000, 1200)] + ([fit(s, 1000, 1200)] if s is not None else []); W(f"crops/{i:02}.png", np.hstack(o)); i += 1
        if s is None: print(e["name"], "has no \"photo\" in scene.json: the inspector cannot compare it")
    t = [np.nonzero(comp.letters(c.p, q, c.s.W, c.s.H) > .3) for q in c.q.get("type", [])]; t = [q for q in t if len(q[0])]
    if t: y0, y1, x0, x1 = min(q[0].min() for q in t), max(q[0].max() for q in t), min(q[1].min() for q in t), max(q[1].max() for q in t); W("title.png", im[int(max(y0 - 160, 0) * k):int((y1 + 160) * k), int(max(x0 - 160, 0) * k):int((x1 + 160) * k)])
    print(D)


def ab(P, old, new, box=None):
    D = os.path.join(P, "work/critics", "ab"); os.makedirs(D, exist_ok=True); I = {"old": read(old), "new": read(new)}
    if box: I = {k: v[int(box[1] * v.shape[0]):int(box[3] * v.shape[0]), int(box[0] * v.shape[1]):int(box[2] * v.shape[1])] for k, v in I.items()}
    a = random.choice(["old", "new"]); b = "new" if a == "old" else "old"; T = lambda q, t: cv2.copyMakeBorder(cv2.putText(cv2.copyMakeBorder(fit(I[q], 1000, 1250), 60, 0, 0, 0, cv2.BORDER_CONSTANT, value=(255,) * 3), t, (480, 46), 0, 1.4, (0, 0, 0), 3), 0, 0, 10, 10, cv2.BORDER_CONSTANT, value=(255,) * 3)
    for n, (l, r) in (("first", (a, b)), ("second", (b, a))): cv2.imwrite(f"{D}/{n}.png", np.hstack([T(l, "A"), T(r, "B")]))
    json.dump({"first": {"A": a, "B": b}, "second": {"A": b, "B": a}}, open(D + "/key.json", "w")); print(D)


def verdict(key, one, two):
    """The same picture must win on both sheets."""
    p = [key[s].get(c["choice"], "tie") for s, c in (("first", one), ("second", two))]; return p[0] if p[0] == p[1] else "tie"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("project"); ap.add_argument("do", choices=["packet", "ab", "look", "verdict"]); ap.add_argument("a"); ap.add_argument("b", nargs="?"); ap.add_argument("--box", type=lambda s: [float(q) for q in s.split(",")]); v = ap.parse_args()
    if v.do == "packet": packet(v.project, v.a)
    elif v.do == "ab": ab(v.project, v.a, v.b, v.box)
    elif v.do == "verdict": print(verdict(json.load(open(os.path.join(v.project, "work/critics/ab/key.json"))), json.load(open(v.a)), json.load(open(v.b))))
    else:
        i = read(v.a); q = [float(s) for s in v.b.split(",")]; W = load(v.project, "scene.json")["canvas"][0]; k = [i.shape[1], i.shape[0]] * 2 if max(q) <= 1 else [i.shape[1] / W] * 4; x0, y0, x1, y1 = [int(a * b) for a, b in zip(q, k)]; f = os.path.join(v.project, "work/critics/look.png"); os.makedirs(os.path.dirname(f), exist_ok=True); cv2.imwrite(f, i[y0:y1, x0:x1]); print(f)
