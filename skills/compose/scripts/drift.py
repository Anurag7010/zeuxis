"""After every render: has the light moved away from what was approved?

  python drift.py PROJECT out/v5.png [--allow REGION ...]

Compares the render with plan.json, the approved comp and the version before it. Writes work/drift/NAME.png (thumbnail,
greyscale, five tones, numbers over time) and adds a line to work/drift/history.json. Exit code 1 means DRIFTED.

DRIFTED       a key or opening region, the whole picture or its contrast is more than limit_L outside the plan's band.
              The band runs from the target (from the reference) to the approved comp: both were agreed to be right.
SIDE EFFECT   a region moved more than limit_L since the last version, but no dial that was turned (and no --allow) covers it.
To clear it, correct the light, or record why the new value is better: python plan.py PROJECT accept REGION VALUE "why".
"""
import argparse, os, sys
import cv2
import numpy as np
from measure import lab, read
from plan import load, store, values

TONES = np.array([10, 30, 50, 70, 90])                       # five equal steps of L*


def group(name, plan):
    """Names a dial may use for a region: its own name, its role, and faces for face_left, face_right ..."""
    r = plan["regions"].get(name, {})
    return {name, r.get("role", name), name.split("_")[0], name.split("_")[0] + "s"}


def band(t):
    """The agreed range for one region. A target changed on purpose (plan.py accept) replaces the comp's value."""
    q = [t["target"]["L"]] + ([] if t.get("accepted") else [t["comp"]["L"]])
    return min(q), max(q)


def judge(now, plan, prev=None, allowed=()):
    """Returns (drifted, side_effects, watched): lists of (region, value, compared with, difference)."""
    lim, drifted, side, watched = plan["limit_L"], [], [], []
    targets = {"whole": ("key", plan["whole"]), "contrast": ("key", plan["contrast"])}
    targets.update({n: (r["role"], r) for n, r in plan["regions"].items()})
    for n, (role, t) in targets.items():
        v = now[n]["L"]
        near = float(np.clip(v, *band(t)))
        d = round(v - near, 1)
        if abs(d) > lim:
            (watched if role == "watch" else drifted).append((n, v, near, d))
        if prev:
            d = round(v - prev[n]["L"], 1)
            if abs(d) > lim and not group(n, plan) & set(allowed):
                side.append((n, v, prev[n]["L"], d))
    return drifted, side, watched


def turned(dials, since):
    """Plan regions covered by the dials that changed since the last render."""
    d = dials.get("dials", {})
    return {m for k, q in d.items() if since and q["value"] != since.get(k, q["value"]) for m in q["moves"]}


def sheet(im, plan, hist, verdict, path):
    H = 1000
    th = cv2.resize(im, (round(im.shape[1] * H / im.shape[0]), H), interpolation=cv2.INTER_AREA)
    L = lab(im)[..., 0]
    grey = lambda a: cv2.cvtColor(cv2.resize((np.clip(a, 0, 100) * 2.55).astype("u1"), (th.shape[1] // 2, H // 2), interpolation=cv2.INTER_AREA), cv2.COLOR_GRAY2BGR)
    tone = grey(TONES[np.clip((cv2.GaussianBlur(L, (0, 0), 3) // 20).astype(int), 0, 4)].astype("f4"))
    W = 900
    g = np.full((H, W, 3), 28, "u1")
    text = lambda s, x, y, c=(225, 225, 225), k=.5: cv2.putText(g, s, (x, y), cv2.FONT_HERSHEY_SIMPLEX, k, c, 1, cv2.LINE_AA)
    text(verdict, 16, 30, (90, 90, 255) if verdict != "ON PLAN" else (120, 230, 120), .75)
    names = ["whole", "contrast", *plan["regions"]]
    n = max(len(hist) - 1, 1)
    h = (H - 60) // len(names)
    for i, k in enumerate(names):
        a0, a1 = band(plan["regions"].get(k) or plan[k])
        y0, lim = 60 + i * h, plan["limit_L"]
        v = [q["values"][k]["L"] for q in hist]
        lo, hi = min(v + [a0 - 2 * lim]), max(v + [a1 + 2 * lim])
        Y = lambda a: int(y0 + h - 14 - (a - lo) / (hi - lo) * (h - 24))
        X = lambda j: int(190 + j * (W - 280) / n)
        cv2.rectangle(g, (190, Y(a1 + lim)), (W - 90, Y(a0 - lim)), (52, 62, 48), -1)
        cv2.rectangle(g, (190, Y(a1)), (W - 90, Y(a0)), (80, 110, 80), -1)
        cv2.polylines(g, [np.array([(X(j), Y(a)) for j, a in enumerate(v)], "i4")], False, (90, 190, 255), 2, cv2.LINE_AA)
        off = not a0 - lim <= v[-1] <= a1 + lim
        text(k, 16, y0 + h // 2); text(f"plan {a0:.0f}" + (f" to {a1:.0f}" if round(a1) != round(a0) else ""), 16, y0 + h // 2 + 18, (150, 150, 150), .4)
        text(f"{v[-1]:.1f}", W - 78, Y(v[-1]) + 5, (100, 110, 255) if off else (225, 225, 225))
    cv2.imwrite(path, np.hstack([th, np.vstack([grey(L), tone])[:H], g]))


def run(project, render, allow=()):
    plan = load(project, "plan.json")
    os.makedirs(os.path.join(project, "work/drift"), exist_ok=True)
    hist = load(project, "work/drift/history.json", [])
    boxes = {n: r["box"] for n, r in plan["regions"].items()}
    if not hist:
        hist = [{"name": plan["approved_comp"], "values": values(read(os.path.join(project, plan["approved_comp"])), boxes), "dials": {}}]
    hist = [h for h in hist if h["name"] != render]          # rendering the same version again replaces its line
    im = read(os.path.join(project, render))
    now, dials = values(im, boxes), load(project, "dials.json", {"none": 0})
    allowed = set(allow) | turned(dials, hist[-1]["dials"])
    drifted, side, watched = judge(now, plan, hist[-1]["values"], allowed)
    verdict = " + ".join([w for w, q in (("DRIFTED", drifted), ("SIDE EFFECT", side)) if q]) or "ON PLAN"
    hist.append({"name": render, "values": now, "verdict": verdict, "dials": {k: q["value"] for k, q in dials.get("dials", {}).items()}})
    store(project, "work/drift/history.json", hist)
    out = os.path.join("work/drift", os.path.splitext(os.path.basename(render))[0] + ".png")
    sheet(im, plan, hist, verdict, os.path.join(project, out))
    return verdict, drifted, side, watched, now, out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project"); ap.add_argument("render"); ap.add_argument("--allow", action="append", default=[])
    a = ap.parse_args()
    verdict, drifted, side, watched, now, out = run(a.project, a.render, a.allow)
    print(f"{verdict}   {a.render}")
    for w, q in (("off plan", drifted), ("moved without being asked", side), ("watch", watched)):
        for n, v, t, d in q: print(f"  {w}: {n} {t:.1f} -> {v:.1f} ({d:+.1f} L*)")
    print("look at", os.path.join(a.project, out))
    sys.exit(verdict != "ON PLAN")
