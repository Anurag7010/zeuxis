"""M3 gate: every version 1 cutout with a known fault must be flagged; the four recuts must have both wings, hair, snake and no crumbs.
Known result: 7 of 9 old faults. The lost second wing and the trimmed curls are not found by colour, so this gate fails.
Needs edit-1, tests/known_faults and the matting model. About 30 s:  python gate_cut.py [OUT_DIR]
"""
import collections, os, sys
from concurrent.futures import ProcessPoolExecutor
import cv2
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T + "/../skills/compose/scripts")
import inspect_cut, matte
from trace import load
E1 = os.path.expanduser("~/Desktop/photo-manip/edit-1/"); S = E1 + "assets/src/"
B, N, M = S + "t_barbaro.jpg", S + "t_neptune.jpg", S + "tiepolo_monarchy.jpg"; P = T + "/known_faults/photo_%s.png"
OLD = {"blue": (B, "fig/blue", (980, 1163)), "angel": (B, "fig/angel", (1635, 938)), "god": (N, "fig/god", (2268, 1540)),
       "fame": (M, "fig/fame", (230, 220)), "yamal": (P % "yamal", "yamal_cut", (0, 0)), "mbappe": (P % "mbappe", "mbappe_cut", (0, 0))}
# version 1's faults: what, the finding that would show it, and the box (photo pixels) the finding must lie in
FAULTS = {"blue": [("snake lost", "missing", (1480, 1370, 1610, 1500)), ("curls cut to a cap", "missing", (1050, 1210, 1250, 1360))],
          "angel": [("second wing lost", "missing", (2050, 980, 2170, 1150)), ("faceted outline", "straight", (1640, 950, 1900, 1500))],
          "god": [("ochre slab kept", "kept", (2300, 1560, 2560, 1720)), ("faceted robe", "straight", (2350, 1850, 2800, 2450))],
          "fame": [("cloud lozenge", "gaps", (700, 400, 1200, 700))], "yamal": [("hair crumbs", "crumbs", (270, 190, 720, 600))], "mbappe": [("finger gaps", "gaps", (290, 130, 400, 320))]}
# a point that must be solid in the recut: what version 1 lost
MUST = {"blue": [("snake", 1585, 1432), ("curls", 1095, 1300), ("beard", 1218, 1308)], "angel": [("second wing", 2110, 1090), ("wing tip", 2146, 1010), ("wreath", 1735, 1215)],
        "yamal": [("curls", 420, 260), ("glove", 960, 450)], "mbappe": [("hand", 260, 260), ("hair", 500, 60)]}


def old(n):
    cv2.setNumThreads(2); photo, f, at = OLD[n]; F = inspect_cut.run(cv2.imread(photo), cv2.imread(f"{E1}work/{f}.png", -1), f"{OUT}/v1_{n}", at)["findings"]
    return [(any(g["kind"] == k and x0 <= g["at"][0] <= x1 and y0 <= g["at"][1] <= y1 for g in F), f"v1 {n}: {w}") for w, k, (x0, y0, x1, y1) in FAULTS[n]]


def new(n):
    p = load(f"{T}/paths/{n}.json"); im = cv2.imread(OLD[n][0]); r, _, _ = matte.cut(im[..., ::-1], p); c = cv2.cvtColor(r, cv2.COLOR_RGBA2BGRA)
    k = collections.Counter(f["kind"] for f in inspect_cut.run(im, c, f"{OUT}/v2_{n}", path=p)["findings"]); cv2.imwrite(f"{OUT}/v2_{n}/cut.png", c)
    lost = [w for w, x, y in MUST[n] if r[y, x, 3] < 200]
    return [(not lost and not k["crumbs"], f"v2 {n}: lost {lost or 'nothing'}, crumbs {k['crumbs']}; to look at: {dict(k)}")]


OUT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else T + "/known_faults/cuts"
if __name__ == "__main__":
    with ProcessPoolExecutor(2) as e: res = [r for f in [e.submit(old, n) for n in OLD] + [e.submit(new, n) for n in MUST] for r in f.result()]
    for ok, s in res: print("PASS" if ok else "FAIL", s)
    sys.exit(not all(ok for ok, _ in res))
