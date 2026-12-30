"""The shape of a cutout: height (px, towards the viewer) and surface normals (x right, y down, z to the viewer).

  form(rgba, kind)   kind "depth"   people and statues: Depth Anything V2 Small, whole and in tiles, on the CPU
                     kind "puff"    clouds, frames, props: rounded inwards from the outline, no model
Shape only decides where light falls; no image content is made. Results are kept in ~/.zeuxis/cache/form, named by the
cutout's checksum, so moving a light does not run the model again.
"""
import hashlib, os
import cv2
import numpy as np
import net

MEAN, STD = np.array([.485, .456, .406], "f4"), np.array([.229, .224, .225], "f4")
_net = []


def _depth(rgb):
    if not _net:
        import onnxruntime as ort
        f = net.path("models", "depth_anything_v2_vits.onnx")
        if not os.path.exists(f): raise SystemExit("the depth model is not installed: run setup.sh")
        o = ort.SessionOptions(); o.enable_cpu_mem_arena = False; _net.append(ort.InferenceSession(f, o, providers=["CPUExecutionProvider"]))    # CoreML splits this model and crawls
    x = ((cv2.resize(rgb, (518, 518), interpolation=cv2.INTER_AREA).astype("f4") / 255 - MEAN) / STD).transpose(2, 0, 1)[None].astype("f4")
    return cv2.resize(np.squeeze(_net[0].run(None, {_net[0].get_inputs()[0].name: x})[0]).astype("f4"), rgb.shape[1::-1], interpolation=cv2.INTER_CUBIC)


def mblur(a, m, r):
    """Blur inside the mask only, so nothing outside bleeds in."""
    s = max(1, int(r / 6)); sz = (max(1, a.shape[1] // s), max(1, a.shape[0] // s))
    f = lambda v: cv2.GaussianBlur(cv2.resize(v.astype("f4"), sz, interpolation=cv2.INTER_AREA), (0, 0), max(r / s, .3))
    o = cv2.resize(f(a * m) / (f(m) + 1e-4), a.shape[1::-1], interpolation=cv2.INTER_CUBIC)
    return cv2.GaussianBlur(o, (0, 0), s * .8) if s > 1 else o                            # enlarging leaves a grid that normals would show


@net.heavy()
def _figure(rgb, m, n=2):
    base = _depth(rgb); H, W = base.shape; acc, wt = np.zeros_like(base), np.full_like(base, 1e-4); th, tw = int(H / n * 1.5), int(W / n * 1.5)
    for y in np.linspace(0, H - th, n + 1).astype(int):
        for x in np.linspace(0, W - tw, n + 1).astype(int):
            s = np.s_[y:y + th, x:x + tw]; k = m[s] > .5
            if k.sum() < 2000: continue
            t = _depth(rgb[s]); g, c = np.linalg.lstsq(np.stack([t[k], np.ones(k.sum())], 1), base[s][k], rcond=None)[0]
            if g <= 0: continue
            w = np.outer(np.hanning(th + 2)[1:-1], np.hanning(tw + 2)[1:-1]).astype("f4"); acc[s] += (g * t + c) * w; wt[s] += w
    f = acc / wt; r = max(H, W) / (n * 14)                                            # tiles add small forms, the whole keeps the big one
    d = np.where(wt > .01, mblur(base, m, r) + f - mblur(f, m, r), base); v = d[m > .5]
    return (d - v.mean()) / (v.std() + 1e-6)


def _round(m, R):
    d = np.clip(cv2.distanceTransform(cv2.copyMakeBorder((m > .5).astype("u1"), 1, 1, 1, 1, cv2.BORDER_REPLICATE), cv2.DIST_L2, 5)[1:-1, 1:-1] / R, 0, 1); return np.sqrt(1 - (1 - d) ** 2) * R


def normals(h):
    gx, gy = cv2.Sobel(h, cv2.CV_32F, 1, 0, ksize=3) / 8, cv2.Sobel(h, cv2.CV_32F, 0, 1, ksize=3) / 8
    n = np.dstack([-gx, -gy, np.ones_like(gx)]); return n / np.linalg.norm(n, axis=2, keepdims=True)


def form(rgba, kind="depth"):
    """rgba: uint8 RGBA. Height and normals over the whole picture; zero and facing the viewer outside the cutout."""
    key = hashlib.sha256(kind.encode() + b"3" + str(rgba.shape).encode() + rgba.tobytes()).hexdigest()[:32]; f = net.path("cache", "form", key + ".npz")
    a = rgba[..., 3].astype("f4") / 255; h = np.zeros(a.shape, "f4"); ys, xs = np.where(a > .5)
    if os.path.exists(f):
        with np.load(f) as d: y, x = d["at"]; h[y:y + d["h"].shape[0], x:x + d["h"].shape[1]] = d["h"]
    else:
        if len(ys):
            c = np.s_[max(ys.min() - 24, 0):ys.max() + 24, max(xs.min() - 24, 0):xs.max() + 24]; m = a[c]; size = float(np.sqrt((m > .5).sum()))
            if kind == "depth":
                z = _figure((rgba[c][..., :3] * m[..., None] + 128 * (1 - m[..., None])).astype("u1"), m) * size * .16         # plausible thickness; grey behind, not the old room
                z = .4 * mblur(z, m, size * .004) + .6 * mblur(z, m, size * .012)
                q = z + _round(m, size * .055) * .8                                    # solid things turn away at their outline
            elif kind == "puff":
                w = 2 * cv2.distanceTransform((m > .5).astype("u1"), cv2.DIST_L2, 5).max(); q = sum(mblur(_round(m, max(w * k, 3)), m, max(w * k * .25, 1)) for k in (.12, .4)) * .7
            else: raise ValueError("kind is depth or puff, not " + kind)
            h[c] = np.where(m > .02, q, 0)
        os.makedirs(os.path.dirname(f), exist_ok=True); t = f"{f}.{os.getpid()}.npz"
        y0, y1, x0, x1 = (max(ys.min() - 24, 0), ys.max() + 24, max(xs.min() - 24, 0), xs.max() + 24) if len(ys) else (0, 1, 0, 1)
        np.savez(t, h=h[y0:y1, x0:x1], at=(y0, x0)); os.replace(t, f)                     # full precision: rounded heights show as bands
    n = normals(h); k = cv2.erode((a > .9).astype("u1"), np.ones((7, 7)), borderType=cv2.BORDER_CONSTANT, borderValue=1)
    if k.any() and not k.all():                                                         # where the shape ends the slope is a cliff that would catch the light: let the outer pixels lean like the ones inside
        d, lab = cv2.distanceTransformWithLabels(1 - k, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); e = (k == 0) & (d < 10) & (a > 0); near = np.zeros((lab.max() + 1, 3), "f4"); near[lab[k > 0]] = n[k > 0]; n[e] = near[lab[e]]
    n[rgba[..., 3] < 5] = (0, 0, 1); return h, n


def existing_light(rgb, m, n):
    """The light already in a photo: which side it comes from (x right, y down), how much of the shading that explains
    (0 to 1; below about .3 do not trust the side), and its broad shading. How far in front or behind cannot be read from
    one photo, so it is not reported. Give the mask of ONE material (skin), or colours are taken for light."""
    L = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype("f4") / 255; k = (m > .9) & (L > .03) & (L < .97)
    if k.sum() < 400: return None
    lin = L ** 2.2; A = np.c_[n[k], np.ones(k.sum())]; w = np.linalg.lstsq(A, lin[k], rcond=None)[0]
    shade = np.clip(n @ w[:3] + w[3], .15 * np.median(lin[k]), None); fit = 1 - np.var(lin[k] - A @ w) / (np.var(lin[k]) + 1e-9)
    return {"side": (w[:2] / (np.linalg.norm(w[:2]) + 1e-9)).round(2).tolist(), "explains": round(float(fit), 2), "shade": shade.astype("f4")}


def weaken(old, m, amount=.7, most=.35):
    """Gain that takes out part of the old light, broad shading only, never more than most (in stops), and less the less
    sure the reading is."""
    shade, amount = old["shade"], amount * np.clip(old["explains"] / .5, 0, 1)
    s = np.log2(np.maximum(shade, 1e-4)); s = mblur(s - np.median(s[m > .9]), m, np.sqrt((m > .5).sum()) * .05); return np.exp2(np.clip(-s * amount, -most, most)) * (m > .02) + (m <= .02)
