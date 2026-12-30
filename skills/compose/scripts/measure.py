"""Light table for one or more images: mean L*, L* of named regions, share of bright pixels, mean chroma.

  python measure.py IMAGE [IMAGE ...] [--region NAME=x0,y0,x1,y1 ...] [--json]

Regions are in 2400x3000 canvas pixels and are scaled to the image. Without --region the two boxes of the
El Clasico table are used: the opening, and the gap between the heads.
Images are area-resampled to 1200 px wide first, so film grain does not count as contrast.
"""
import argparse, json, os
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np

CANVAS = 2400
WIDTH = 1200
CLASICO = {"opening": (800, 700, 1600, 1300), "gap": (1130, 850, 1270, 1050)}


def lab(im):
    """BGR uint8 -> CIE L*a*b* (D65) float, 1200 px wide."""
    h, w = im.shape[:2]
    im = cv2.resize(im[..., :3], (WIDTH, round(h * WIDTH / w)), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(im.astype("f4") / 255, cv2.COLOR_BGR2LAB)


def region(a, box, canvas=CANVAS):
    s = a.shape[1] / canvas
    x0, y0, x1, y1 = (round(v * s) for v in box)
    c = a[max(y0, 0):y1, max(x0, 0):x1]
    if not c.size:
        raise ValueError(f"region {box} is outside the image")
    return c


def measure(im, regions=CLASICO):
    p = lab(im)
    L = p[..., 0]
    r = {"mean_L": L.mean()}
    r.update({f"{k}_L": region(L, b).mean() for k, b in regions.items()})
    r["bright_pct"] = (L > 75).mean() * 100
    r["chroma"] = np.hypot(p[..., 1], p[..., 2]).mean()
    return {k: round(float(v), 2) for k, v in r.items()}


def read(path):
    im = cv2.imread(path)
    if im is None:
        raise SystemExit(f"cannot read image: {path}")
    return im


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("images", nargs="+")
    ap.add_argument("--region", action="append", default=[])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    regions = {k: tuple(float(v) for v in b.split(",")) for k, b in (r.split("=", 1) for r in a.region)} or CLASICO
    with ThreadPoolExecutor(4) as ex:
        rows = dict(zip(a.images, ex.map(lambda f: measure(read(f), regions), a.images)))
    if a.json:
        print(json.dumps(rows, indent=1))
    else:
        cols = list(next(iter(rows.values())))
        print(f'{"image":28}' + "".join(f"{c:>12}" for c in cols))
        for f, r in rows.items():
            print(f"{os.path.basename(f)[-28:]:28}" + "".join(f"{r[c]:12.1f}" for c in cols))
