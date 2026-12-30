"""Does the poster still read when it is tiny? 300 px wide, five greys: the light, faces, frame and title must separate.

  python tones.py RENDER.png OUT.png --part light=x0,y0,x1,y1 --part face1=... --part title=... [--pair title:sky ...]

Boxes are in pixels of a 2400-wide render. Each part gets the grey most of it has. A part whose name starts with "title"
is lettering: most of its box is the gaps, so its letters are measured, as the tenth of the box furthest from the rest. Every --pair must differ by at least
one of the five steps and 8 L*; without pairs, the first part (the light) is compared with all others.
"""
import argparse, sys
import cv2
import numpy as np
from measure import read


def tones(im, parts, pairs=None, steps=5):
    s = cv2.resize(im, (300, round(im.shape[0] * 300 / im.shape[1])), interpolation=cv2.INTER_AREA); L = cv2.cvtColor(s[..., :3].astype("f4") / 255, cv2.COLOR_BGR2LAB)[..., 0]; lo, hi = np.percentile(L, [1, 99]); q = np.clip((L - lo) / (hi - lo + 1e-6) * steps, 0, steps - 1e-3).astype(int); k = 300 / 2400; out = {}
    for n, b in parts.items():
        x0, y0, x1, y1 = [int(round(v * k)) for v in b]; l = L[y0:y1, x0:x1]; t = q[y0:y1, x0:x1]
        if n.startswith("title"): d = np.abs(l - np.median(l)); m = d >= np.percentile(d, 90); l, t = l[m], t[m]
        out[n] = int(np.bincount(t.ravel(), minlength=steps).argmax()), float(np.median(l))
    names = list(parts); pairs = pairs or [(names[0], n) for n in names[1:]]
    return q, out, [(a, b, out[a][0] != out[b][0] and abs(out[a][1] - out[b][1]) >= 8) for a, b in pairs]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("render"); ap.add_argument("out"); ap.add_argument("--part", action="append", required=True); ap.add_argument("--pair", action="append")
    v = ap.parse_args(); parts = {p.split("=")[0]: [float(x) for x in p.split("=")[1].split(",")] for p in v.part}; q, o, r = tones(read(v.render), parts, [p.split(":") for p in v.pair] if v.pair else None)
    im = cv2.resize((q * 255 // 4).astype("u1"), None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST); im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
    for n, b in parts.items(): x0, y0, x1, y1 = [int(x * 900 / 2400) for x in b]; cv2.rectangle(im, (x0, y0), (x1, y1), (0, 200, 255), 1); cv2.putText(im, n, (x0 + 3, y0 + 13), 0, .42, (0, 200, 255), 1, cv2.LINE_AA)
    cv2.imwrite(v.out, im)
    for n, (t, L) in o.items(): print(f"{n:12} tone {t + 1} of 5, L* {L:.0f}")
    for a, b, ok in r: print("OK  " if ok else "FAIL", a, "against", b)
    sys.exit(not all(ok for *_, ok in r))
