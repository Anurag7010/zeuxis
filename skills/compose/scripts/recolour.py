"""Give painted or photographed cloth another hue. Lightness is never touched, so folds, light and brushwork stay.

  python recolour.py CUT.png PATH.json OUT.png --to r,g,b [--amount .8]

Only the "cloth" regions of the path change. "protect" regions (skin) and "soft" regions (hair) never do. Not for kits:
a real club's colours stay as photographed.
"""
import argparse
import cv2
import numpy as np
from trace import fill, load


def recolour(rgba, path, to, amount=.8):
    if not path.get("cloth"): raise ValueError("the path has no cloth region: trace what may change")
    L = cv2.cvtColor(rgba[..., :3].astype("f4") / 255, cv2.COLOR_RGB2LAB); t = cv2.cvtColor(np.float32([[to]]) / 255, cv2.COLOR_RGB2LAB)[0, 0, 1:]
    m = fill(rgba.shape[:2], path["cloth"]); keep = np.maximum(fill(rgba.shape[:2], path.get("protect")), fill(rgba.shape[:2], path.get("soft")))
    m = cv2.GaussianBlur(m, (0, 0), 1.2) * (1 - keep)
    c = np.linalg.norm(L[..., 1:], axis=2); ref = max(np.median(c[(m > .5) & (rgba[..., 3] > 200)]), 4)
    new = t * np.clip(c / ref, .4, 1.6)[..., None]                                   # strong colour stays stronger than weak
    L[..., 1:] += (new - L[..., 1:]) * (m * amount)[..., None]
    out = rgba.copy(); out[..., :3] = np.where(m[..., None] > 0, (cv2.cvtColor(L, cv2.COLOR_LAB2RGB).clip(0, 1) * 255).round(), rgba[..., :3]); return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for n in ("cut", "path", "out"): ap.add_argument(n)
    ap.add_argument("--to", required=True); ap.add_argument("--amount", type=float, default=.8); v = ap.parse_args()
    r = recolour(cv2.cvtColor(cv2.imread(v.cut, -1), cv2.COLOR_BGRA2RGBA), load(v.path), [float(x) for x in v.to.split(",")], v.amount)
    cv2.imwrite(v.out, cv2.cvtColor(r, cv2.COLOR_RGBA2BGRA)); print("wrote", v.out)
