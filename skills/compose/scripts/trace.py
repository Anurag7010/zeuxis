"""Trace a cut by eye: look at zoomed tiles with a labelled grid, place points by their photo coordinates, look again.

  python trace.py PHOTO tile OUT.png --box x0,y0,x1,y1 [--zoom 2] [--path P.json] [--plain]     the photo, grid and path
  python trace.py P.json add KIND "x,y x,y x,y ..."                             a new outline
  python trace.py P.json move KIND N I x,y      python trace.py P.json insert KIND N I "x,y ..."    (I: before point I)
  python trace.py P.json delete KIND N [I]      python trace.py P.json list

include  what belongs to the subject. The path only has to be within about 6 px of the edge: the photo decides the rest.
exclude  holes: gaps between fingers, inside an arm.
soft     hair, fur, feathers, fringe. Draw it generously, from solid hair to well outside the last strand.
solid    surely subject, inside a soft region: the middle of the head.
cloth    what recolour.py may change.      protect  what it must not.
strands  a line along a hair that the cut lost, root first. matte.py paints it on its own layer.
hidden   something in front of the subject in the photo. It is cut out, and must be covered by a cloud or prop in the poster.
Rows of numbers on the tile are point numbers. A path that cuts inside hair loses the hair: go round it.
"""
import argparse, json, os
import cv2
import numpy as np

KINDS = {"include": (90, 255, 90), "exclude": (70, 70, 255), "soft": (255, 120, 255), "solid": (255, 200, 80), "hidden": (60, 170, 255), "cloth": (160, 220, 60), "protect": (120, 120, 255), "strands": (255, 255, 120)}


def spline(pts, corner=48, n=8):
    """Smooth curve through the points; sharp turns stay corners, as with a pen tool."""
    p = np.array(pts, "f8")
    if len(p) < 3: return p
    a, c = np.roll(p, 1, 0), np.roll(p, -1, 0); u, v = p - a, c - p
    ang = np.degrees(np.arccos(np.clip((u * v).sum(1) / (np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1) + 1e-9), -1, 1)))
    t = c - a; t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
    s = (np.arange(n) / n)[:, None]; out = []
    for i in range(len(p)):
        j = (i + 1) % len(p); d = p[j] - p[i]; L = np.linalg.norm(d); d = d / (L + 1e-9)
        t0, t1 = (d if ang[i] > corner else t[i]), (d if ang[j] > corner else t[j])
        out.append((2*s**3-3*s**2+1)*p[i] + (s**3-2*s**2+s)*L*t0 + (-2*s**3+3*s**2)*p[j] + (s**3-s**2)*L*t1)
    return np.concatenate(out)


def fill(shape, polys, smooth=True):
    m = np.zeros(shape, "u1")
    for q in polys or []:
        q = spline(q) if smooth else np.array(q, "f8")
        cv2.fillPoly(m, [np.round(q * 16).astype("i4")], 255, cv2.LINE_AA, 4)
    return m.astype("f4") / 255


def load(f): return json.load(open(f)) if os.path.exists(f) else {}


def tile(photo, box, zoom, path=None, plain=False):
    im = photo if isinstance(photo, np.ndarray) else cv2.imread(photo)
    if im is None: raise SystemExit(f"cannot read {photo}")
    x0, y0, x1, y1 = max(box[0], 0), max(box[1], 0), min(box[2], im.shape[1]), min(box[3], im.shape[0])
    t = im[y0:y1, x0:x1]
    if t.mean() < 90: t = (255 * (t / 255.0) ** .65).astype("u1")                         # lift dark photos so edges can be seen
    t = cv2.resize(t, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_CUBIC)
    P = lambda q: ((np.array(q, "f8") - [x0, y0]) * zoom)
    if not plain:
        step = next(s for s in (10, 20, 50, 100, 200, 500) if s * zoom >= 45)
        for ax in (0, 1):
            for v in range(-(-(x0, y0)[ax] // step) * step, (x1, y1)[ax], step):
                k = int((v - (x0, y0)[ax]) * zoom)
                ln = np.s_[:, k:k + 1] if ax == 0 else np.s_[k:k + 1, :]
                t[ln] = (t[ln] * .7 + np.array([0, 255, 255]) * .3).astype("u1")
                cv2.putText(t, str(v), (k + 2, 11) if ax == 0 else (2, k - 2), 0, .4, (0, 0, 0), 3, cv2.LINE_AA); cv2.putText(t, str(v), (k + 2, 11) if ax == 0 else (2, k - 2), 0, .4, (0, 255, 255), 1, cv2.LINE_AA)
    for kind, c in KINDS.items():
        for q in (path or {}).get(kind, []):
            cv2.polylines(t, [np.round(P(q if kind == "strands" else spline(q)) * 16).astype("i4")], kind != "strands", c, 1, cv2.LINE_AA, 4)
            if not plain:
                for i, (x, y) in enumerate(P(q)):
                    if 0 <= x < t.shape[1] and 0 <= y < t.shape[0]:
                        cv2.circle(t, (int(x), int(y)), 2, (0, 0, 255), -1); cv2.putText(t, str(i), (int(x) + 3, int(y) - 3), 0, .36, c, 1, cv2.LINE_AA)
    return t


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("file"); s = ap.add_subparsers(dest="c", required=True)
    a = s.add_parser("tile"); a.add_argument("out"); a.add_argument("--box", required=True); a.add_argument("--zoom", type=float, default=2); a.add_argument("--path"); a.add_argument("--plain", action="store_true")
    for c, extra in (("add", ["points"]), ("move", ["n", "i", "points"]), ("insert", ["n", "i", "points"]), ("delete", ["n"])):
        a = s.add_parser(c); a.add_argument("kind", choices=KINDS)
        for e in extra: a.add_argument(e, type=str if e == "points" else int)
        if c == "delete": a.add_argument("i", type=int, nargs="?")
    s.add_parser("list"); v = ap.parse_args()
    if v.c == "tile":
        cv2.imwrite(v.out, tile(v.file, [int(x) for x in v.box.split(",")], v.zoom, load(v.path) if v.path else None, v.plain)); print("look at", v.out)
    else:
        d = load(v.file); pts = [[float(x) for x in p.split(",")] for p in getattr(v, "points", "").split()]
        if v.c == "add": d.setdefault(v.kind, []).append(pts)
        elif v.c == "move": d[v.kind][v.n][v.i] = pts[0]
        elif v.c == "insert": d[v.kind][v.n][v.i:v.i] = pts
        elif v.c == "delete":
            if v.i is None: del d[v.kind][v.n]
            else: del d[v.kind][v.n][v.i]
        if v.c != "list": json.dump(d, open(v.file, "w"))
        for k in KINDS:
            for n, q in enumerate(d.get(k, [])): q = np.array(q); print(f"{k} {n}: {len(q)} points, x {q[:,0].min():.0f}-{q[:,0].max():.0f}, y {q[:,1].min():.0f}-{q[:,1].max():.0f}")
