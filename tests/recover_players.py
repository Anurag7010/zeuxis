"""Rebuild the two original El Clasico player photos, which were replaced on 2026-12-28, for use as reference only.

The version 1 cutouts still hold the photo under zero alpha, but the edge band was overwritten. The tracing tiles in
work/t hold that band, enlarged, brightened by gamma .6 and overdrawn with a grid. This undoes the three steps.
The result is close to the original, not identical: overdrawn lines, and the edge
band where no tile reaches (Yamal's left shoulder, a strip under Mbappe's waist), are filled from their neighbours.
"""
import os
import cv2
import numpy as np

E1 = os.path.expanduser("~/Desktop/photo-manip/edit-1/")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "known_faults")
# tile: scale, and the photo coordinate of its first strong grid line, modulo 100 (x, y)
TILES = {"yamal": [("y3", 1.7, 60, 50), ("y1", 2.0, 30, 10)], "mbappe": [("m3", 1.8, 20, 80), ("m2", 2.1, 0, 0), ("m1", 1.4, 0, 80)]}


def clean(t):
    """Tile without grid, labels, path or anchors, back in the photo's own tones."""
    b, g, r = [t[..., i].astype("i4") for i in range(3)]
    ink = ((g - b > 90) & (r - b > 90) & (abs(r - g) < 60)) | ((g - r > 70) & (g - b > 70)) | ((r - g > 90) & (b - g > 90)) | ((r > 190) & (g < 60) & (b < 60))
    lines = np.zeros(t.shape[:2], bool)
    h = t.astype("f4").sum(2)
    for ax in (0, 1):
        d = (b < np.minimum(g, r) - 25).mean(ax) > .35
        lines |= d[None, :] if ax == 0 else d[:, None]
    m = cv2.dilate((ink | lines).astype("u1"), np.ones((3, 3), "u1"))
    f = cv2.inpaint(t, m, 3, cv2.INPAINT_TELEA)
    return (255 * (f / 255.0) ** (1 / .6)).round().clip(0, 255).astype("u1"), m


def recover(name):
    rgba = cv2.imread(f"{E1}work/{name}_cut.png", -1)
    im, H, W = rgba[..., :3].copy(), *rgba.shape[:2]
    e = cv2.absdiff(cv2.dilate(rgba[..., 3], np.ones((3, 3))), cv2.erode(rgba[..., 3], np.ones((3, 3)))) > 0
    band = cv2.dilate(e.astype("u1"), cv2.getStructuringElement(2, (61, 61)))          # everything version 1 repainted
    done = np.zeros((H, W), bool)
    for tile, s, px, py in TILES[name]:
        t, ink = clean(cv2.imread(f"{E1}work/t/{tile}.png"))
        w, h = round(t.shape[1] / s), round(t.shape[0] / s)
        t = cv2.resize(t, (w, h), interpolation=cv2.INTER_AREA)
        best = None
        for x0 in range(-(px), W, 100):
            for y0 in range(-(py), H, 100):
                if x0 < 0 or y0 < 0 or x0 >= W - 50 or y0 >= H - 50:
                    continue
                c = im[y0:y0 + h, x0:x0 + w]
                if min(c.shape[:2]) < 100:
                    continue
                q = t[:c.shape[0], :c.shape[1]]
                k = band[y0:y0 + h, x0:x0 + w] == 0
                if k.sum() < 5000:
                    continue
                d = np.abs(c.astype("i2") - q)[k].mean()
                if best is None or d < best[0]:
                    best = (d, x0, y0)
        d, x0, y0 = best
        c = im[y0:y0 + h, x0:x0 + w]
        q = t[:c.shape[0], :c.shape[1]]
        k = (band[y0:y0 + h, x0:x0 + w] > 0) & ~done[y0:y0 + h, x0:x0 + w]
        c[k] = q[k]
        done[y0:y0 + h, x0:x0 + w] |= k
        print(f"{name}: tile {tile} fits at x {x0}, y {y0}, mean error {d:.1f} levels")
    # where no tile reaches, version 1's edge colour is smeared over the background: fill from outside the figure instead
    a = rgba[..., 3] > 127
    lost = (band > 0) & ~done & ~a
    near = cv2.dilate(lost.astype("u1"), np.ones((71, 71), "u1")) > 0
    im[lost] = cv2.inpaint(im, (lost | (a & near)).astype("u1"), 3, cv2.INPAINT_TELEA)[lost]
    return im, done, band


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for n in TILES:
        im, done, band = recover(n)
        cv2.imwrite(f"{OUT}/photo_{n}.png", im)
        print(f"{n}: {100 * done.sum() / max((band > 0).sum(), 1):.0f}% of the repainted band recovered")
