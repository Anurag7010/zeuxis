"""Cut a subject out along a traced path, letting the photo decide the exact edge and every strand of hair.

  python matte.py PHOTO PATH.json OUT.png [--edge 6] [--method vitmatte|closed]

The path (see trace.py) says roughly where the subject is. A narrow band around it is unknown, wide inside "soft"
regions, and a matting method solves the alpha there from the photo. The old background's colour is then removed from
the strands (true foreground estimate). Scraps that are attached to nothing are dropped.
vitmatte  ViTMatte small, about 100 MB. The default.      closed  closed-form matting, no model needed.
If PATH.json has "strands" (lines along hairs that were lost, root first), they are painted as thin tapering strokes in
colours taken from the hair at each root, and saved apart as OUT_strands.png: keep them on their own labelled layer.
"""
import argparse, os
import cv2
import numpy as np
import net
from trace import fill, load

SIDE = 640                                                  # tile for the model: about 1.5 GB at most


def trimap(shape, path, edge):
    """1 subject, 0 background, .5 to be solved."""
    p = fill(shape, path["include"]) * (1 - fill(shape, path.get("exclude"))) * (1 - fill(shape, path.get("hidden")))
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * edge + 1,) * 2); m = (p > .5).astype("u1")
    # the photo's border is not an edge of the subject: a figure cut off by the frame stays solid there
    t = np.where(cv2.erode(m, k, borderType=cv2.BORDER_REPLICATE) > 0, 1, np.where(cv2.dilate(m, k) > 0, .5, 0)).astype("f4")
    if path.get("soft"): t[fill(shape, path["soft"]) > .5] = .5
    if path.get("solid"): t[fill(shape, path["solid"]) > .5] = 1
    if path.get("hidden"): t[fill(shape, path["hidden"]) > .5] = 0
    return t


@net.heavy()
def _vitmatte(rgb, tri):
    import onnxruntime as ort
    f = net.path("models", "vitmatte_s.onnx")
    if not os.path.exists(f): raise SystemExit("ViTMatte is not installed: run setup.sh, or use --method closed")
    o = ort.SessionOptions(); o.enable_cpu_mem_arena = False
    s = ort.InferenceSession(f, o, providers=["CPUExecutionProvider"])
    H, W = tri.shape; acc, wt = np.zeros((H, W), "f4"), np.zeros((H, W), "f4")
    x = np.dstack([rgb.astype("f4") / 127.5 - 1, tri]); step = SIDE - 160
    pad = [(0, max(0, SIDE - H)), (0, max(0, SIDE - W)), (0, 0)]; x = np.pad(x, pad, mode="edge"); h, w = x.shape[:2]
    win = np.maximum(np.outer(*[np.hanning(SIDE + 2)[1:-1]] * 2), 1e-3).astype("f4")
    for y in sorted({min(v, h - SIDE) for v in range(0, h, step)}):
        for q in sorted({min(v, w - SIDE) for v in range(0, w, step)}):
            c = x[y:y + SIDE, q:q + SIDE]
            if not ((c[..., 3] > 0) & (c[..., 3] < 1)).any(): continue
            a = np.squeeze(s.run(None, {"pixel_values": c.transpose(2, 0, 1)[None]})[0])
            hh, ww = min(SIDE, H - y), min(SIDE, W - q)
            acc[y:y + hh, q:q + ww] += (a * win)[:hh, :ww]; wt[y:y + hh, q:q + ww] += win[:hh, :ww]
    return acc / np.maximum(wt, 1e-6)


@net.heavy()
def _closed(rgb, tri):
    from pymatting import estimate_alpha_cf
    return estimate_alpha_cf(rgb.astype("f8") / 255, tri.astype("f8")).astype("f4")


def scraps(a, keep=.012):
    """Remove pieces that hang on nothing. Pieces above keep (share of the main body) stay: they may be meant."""
    n, lab, st, _ = cv2.connectedComponentsWithStats((a > .12).astype("u1"), connectivity=8)
    if n < 2: return a, 0
    big = st[1:, 4].max(); bad = [i for i in range(1, n) if st[i, 4] < keep * big]
    m = cv2.dilate(np.isin(lab, bad).astype("u1"), np.ones((5, 5), "u1")) * ~cv2.dilate(np.isin(lab, [i for i in range(1, n) if i not in bad]).astype("u1"), np.ones((3, 3), "u1")).astype(bool)
    return a * (1 - m), len(bad)


def cut(rgb, path, edge=6, method="vitmatte"):
    """RGBA cutout in photo size, and the trimap that was used."""
    from pymatting import estimate_foreground_ml
    t = trimap(rgb.shape[:2], path, edge); unknown = t == .5
    ys, xs = np.where(t > 0); m = 48; s = np.s_[max(ys.min() - m, 0):ys.max() + m, max(xs.min() - m, 0):xs.max() + m]
    a = t.copy(); r = {"vitmatte": _vitmatte, "closed": _closed}[method](rgb[s], t[s])
    a[s] = np.where(unknown[s], r, t[s]); a = np.clip((a - .09) / .88, 0, 1)                # below 9% it is haze, not hair
    a, dropped = scraps(a)
    f = rgb.astype("f4") / 255
    f[s] = estimate_foreground_ml(f[s].astype("f8"), a[s].astype("f8"))
    return np.dstack([(f.clip(0, 1) * 255).round().astype("u1"), (a * 255).round().astype("u1")]), t, dropped


def strands(cutout, lines, width=1.6):
    """Paint lost hairs back on an empty layer. Colour comes from the solid hair around each root."""
    H, W = cutout.shape[:2]; k = 4; lay = np.zeros((H, W, 4), "f4")
    for q in lines:
        q = np.array(q, "f8"); x, y = q[0].astype(int); c = cutout[max(y - 7, 0):y + 8, max(x - 7, 0):x + 8].reshape(-1, 4); c = c[c[:, 3] > 200]
        if not len(c): raise ValueError(f"strand root {x},{y} is not on solid hair")
        # a smooth curve through the points, drawn four times too large and thinner towards the tip
        t = np.arange(len(q)); u = np.linspace(0, t[-1], 60); f = np.polyfit(t, q, min(3, len(q) - 1)); p = sum(np.outer(u ** (len(f) - 1 - i), f[i]) for i in range(len(f)))
        x0, y0 = np.maximum(p.min(0).astype(int) - 4, 0); w, h = (p.max(0).astype(int) + 5 - [x0, y0]); m = np.zeros((h * k, w * k), "u1")
        for i in range(59): cv2.line(m, *[tuple(int(v) for v in (p[j] - [x0, y0]) * k) for j in (i, i + 1)], 255, max(1, round(width * k * (1 - i / 66))), cv2.LINE_AA)
        a = cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA)[:H - y0, :W - x0].astype("f4") / 255; z = lay[y0:y0 + h, x0:x0 + w]
        z[..., :3] = np.where((a > z[..., 3])[..., None], np.median(c[:, :3], 0), z[..., :3]); z[..., 3] = np.maximum(z[..., 3], a)
    lay[..., 3] *= 255; return lay.round().astype("u1")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("photo"); ap.add_argument("path"); ap.add_argument("out"); ap.add_argument("--edge", type=int, default=6); ap.add_argument("--method", choices=["vitmatte", "closed"], default="vitmatte")
    v = ap.parse_args(); im = cv2.imread(v.photo)
    if im is None: raise SystemExit(f"cannot read {v.photo}")
    r, t, n = cut(im[..., ::-1], load(v.path), v.edge, v.method)
    os.makedirs(os.path.dirname(v.out) or ".", exist_ok=True); cv2.imwrite(v.out, cv2.cvtColor(r, cv2.COLOR_RGBA2BGRA))
    p = load(v.path)
    if p.get("strands"): cv2.imwrite(v.out[:-4] + "_strands.png", cv2.cvtColor(strands(r, p["strands"]), cv2.COLOR_RGBA2BGRA)); print(f'painted {len(p["strands"])} strands on their own layer')
    print(f"wrote {v.out}: {(r[..., 3] > 127).mean():.0%} of the photo, {(t == .5).mean():.1%} solved, {n} loose scraps dropped. Now run inspect_cut.py")
