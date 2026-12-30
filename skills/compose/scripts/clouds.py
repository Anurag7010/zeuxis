"""Cloud banks built from many pieces of real cloud, each turned so that its own sunlit side faces the poster's light.

  python clouds.py sky SKY.hdr OUT.npy CHART.png                       once per panorama; look at the chart, choose clouds
  python clouds.py lobes OUT.npy LOBES_DIR yaw,pitch,width [...]       cut those out (degrees); look at each one after
  python clouds.py bank LOBES_DIR SPEC.json OUT_DIR                    one canvas-sized cutout per bank

SPEC  {"canvas": [2400,3000], "light": [1200,930], "seed": 1, "banks": [{"name", "path": [[x,y],...], "size": [min,max],
       "count": 14, "band": "mid", "spread": 60, "dissolve": .5}]}
A path is the line the bank follows; run it as a curl towards the light. size is the width of a piece in pixels.
Pieces are never enlarged beyond 1.25 and the same cloud never appears twice close together, nor twice the same way up.
Bands, far to near, differ in lightness, contrast, colour strength and sharpness together:
"""
import argparse, json, os, sys
import cv2
import numpy as np
import pano

# shadow, middle and light colours; softness in px; how much air lies in front
BANDS = {"far": ((92, 100, 124), (158, 152, 156), (226, 212, 192), 3.0, .45), "back": ((66, 68, 92), (146, 132, 128), (244, 222, 186), 1.8, .25), "mid": ((40, 40, 60), (124, 104, 96), (252, 220, 170), .8, .1),
         "front": ((22, 22, 36), (84, 68, 66), (222, 178, 128), 0, 0), "near": ((9, 11, 20), (30, 27, 34), (92, 72, 60), 6.0, 0)}
__doc__ += "  " + ", ".join(BANDS) + "\n"
MOST = 1.25
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def sky(im):
    """The clear sky behind the clouds: one smooth surface per colour, fitted to the pixels that hold no cloud."""
    h, w = im.shape[:2]; q = cv2.resize(im, (160, 160), interpolation=cv2.INTER_AREA); q = cv2.GaussianBlur(q, (0, 0), 1); Y, X = np.mgrid[-1:1:160j, -1:1:160j]
    A = np.stack([X ** i * Y ** j for i in range(5) for j in range(5 - i)], -1); ok = q[..., 0] > 1e-4; r = q[..., 2] / (q[..., 0] + 1e-6)
    use = np.zeros_like(ok)
    for y in range(0, 160, 40):                                                                         # start from the bluest quarter of every part of the view
        for x in range(0, 160, 40): c = np.s_[y:y + 40, x:x + 40]; use[c] = ok[c] & (r[c] <= np.percentile(r[c][ok[c]], 25)) if ok[c].sum() > 50 else False
    for _ in range(8):
        T = np.log(np.maximum(q[use], 1e-4)); W = np.linalg.lstsq(np.c_[A[use]], T, rcond=None)[0]; B = np.exp(np.clip(A @ W, -9, 3)); raw = 1 - (q[..., 0] - q[..., 2]) / np.maximum(B[..., 0] - B[..., 2], 1e-4)
        new = ok & (raw < .08)
        if new.sum() < 400: break
        use = new
    return cv2.resize(B.astype("f4"), (w, h), interpolation=cv2.INTER_CUBIC)


def key(im):
    """Alpha and lightness of cloud against blue sky, solved, not guessed. im is linear BGR. Cloud is neutral and sky is
    not, so what is left of the sky's blueness (blue minus red) in a pixel is exactly the share of sky in it."""
    B = sky(im); raw = 1 - (im[..., 0] - im[..., 2]) / np.maximum(B[..., 0] - B[..., 2], 1e-4); y = np.float32([.114, .587, .299])
    # a difference of two channels is noisy: smooth it, but along the edges seen in the picture itself
    raw = cv2.ximgproc.guidedFilter(np.sqrt(np.clip(im @ y, 0, 4)).astype("f4"), np.clip(raw, -.5, 1.5).astype("f4"), 10, 4e-4)
    a = np.clip((raw - .08) / .3, 0, 1).astype("f4")                                                       # shaded cloud is lit by blue sky, so a third is already solid
    g = np.clip(((im - (1 - a[..., None]) * B) @ y) / np.maximum(a, .2), 0, None)
    a = a * smooth(.2, .45, cv2.GaussianBlur(g, (0, 0), 6) / np.maximum(B @ y, 1e-4) + smooth(.5, 0, a))      # cloud is never much darker than the sky behind it
    f = lambda v: cv2.GaussianBlur(v, (0, 0), 12); core = a ** 6; t = smooth(.6, .25, a); g = g * (1 - t) + f(g * core) / (f(core) + 1e-4) * t           # thinnest edge: noise, so take the cloud beside it
    return a, g ** (1 / 2.2)


def chart(f, out):
    """The sky with degrees marked, to choose clouds from by eye."""
    im = np.load(f, mmap_mode="r"); k = im.shape[1] // 2048; q = np.asarray(im[::k, ::k], "f4"); q = ((q / np.percentile(q, 97)).clip(0, 1) ** (1 / 2.2) * 255).astype("u1").copy(); W, H = q.shape[1], q.shape[0]
    for d in range(-180, 180, 10): x = int((d / 360 + .5) * W); q[:, x] = q[:, x] // 2 + (0, 90, 90); cv2.putText(q, str(d), (x + 2, 12), 0, .4, (0, 255, 255), 1, cv2.LINE_AA)
    for d in range(10, 90, 10): y = int((1 - d / 90) * H); q[y] = q[y] // 2 + (0, 90, 0); cv2.putText(q, str(d), (2, y - 2), 0, .4, (0, 255, 0), 1, cv2.LINE_AA)
    cv2.imwrite(out, q)


def lobes(f, picks, out):
    """Cut the named clouds. Each gets a view centred on it, so its own patch of sky can be fitted. Never enlarged."""
    os.makedirs(out, exist_ok=True); g_ = os.path.join(out, "lobes.json"); index = json.load(open(g_)) if os.path.exists(g_) else []; im = np.load(f, mmap_mode="r"); W = im.shape[1]
    s = pano.sun(np.vstack([np.asarray(im[::8, ::8], "f4"), np.zeros((im.shape[0] // 8, W // 8, 3), "f4")]))
    for yaw, pitch, fov in picks:
        w = int(2 * W / 360 * 57.3 * np.tan(np.radians(fov / 2))); a, g = key(pano.flat(im, yaw, pitch, fov, w)); r = np.hypot(*(np.mgrid[0:w, 0:w] - w / 2)) / (w / 2)
        a = a * smooth(1.0, .8, r + .25 * (.5 - a)).astype("f4"); n, lab, st, ct = cv2.connectedComponentsWithStats((a > .4).astype("u1"))
        if n < 2: print(f"nothing found at {yaw},{pitch}"); continue
        i = max(range(1, n), key=lambda i: st[i, 4] * np.exp(-(np.hypot(*(ct[i] - w / 2)) / (w * .25)) ** 2)); a = a * cv2.GaussianBlur(cv2.dilate((lab == i).astype("f4"), np.ones((25, 25))), (0, 0), 4)
        rim = r > .84; cutoff = (a[rim] > .25).sum() / max((a > .25).sum(), 1)
        if cutoff > .015: print(f"cut off by its view at {yaw:g},{pitch:g} ({cutoff:.0%}): give a wider view, or leave it"); continue
        x0, y0, ww, hh, _ = st[i]; c = np.s_[max(y0 - 24, 0):y0 + hh + 24, max(x0 - 24, 0):x0 + ww + 24]; a, g = a[c], g[c]; q = g[a > .8]
        if q.size < 2000: print(f"too thin at {yaw},{pitch}"); continue
        # a silver lining can be ten times brighter than the body of the cloud: spread the tones evenly, or the body goes black
        lv = np.percentile(q, np.linspace(.5, 99.7, 33)); lv += np.arange(33) * 1e-6; even = np.interp(g, lv, np.linspace(0, 1, 33)); l = np.log(np.maximum(g, 1e-3)); lo, hi = np.log(lv[[0, -1]]); t = (.55 * even + .45 * np.clip((l - lo) / (hi - lo), 0, 1)).astype("f4")
        yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]; m = [(a * v).sum() / a.sum() for v in (xx, yy)]; o = a * (t - (a * t).sum() / a.sum()); lit = np.array([(o * (xx - m[0])).sum(), (o * (yy - m[1])).sum()]); lit /= np.linalg.norm(lit) + 1e-6           # the bright side as seen
        name = f"{os.path.basename(f)[:-4]}_{yaw:g}_{pitch:g}.png"; cv2.imwrite(os.path.join(out, name), (np.dstack([t, t, t, a]) * 255).round().astype("u1"))
        index = [e for e in index if e["file"] != name] + [{"file": name, "size": [int(a.shape[1]), int(a.shape[0])], "lit": lit.round(3).tolist(), "sun": [round(float(v), 3) for v in pano.light_in_view(s, yaw, pitch)]}]
    json.dump(index, open(g_, "w"), indent=1); return index


def along(path, n):
    p = np.array(path, "f8"); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; t = np.linspace(0, d[-1], n); return np.stack([np.interp(t, d, p[:, 0]), np.interp(t, d, p[:, 1])], 1)


def arrange(bank, index, light, rng, used):
    """Which piece goes where. used: every placement so far in the poster, so repeats are kept apart across banks too."""
    out = []; P = along(bank["path"], bank["count"])
    for i, (x, y) in enumerate(P):
        x, y = x + rng.normal(0, bank.get("spread", 50)), y + rng.normal(0, bank.get("spread", 50)); best = None
        for _ in range(60):
            j = int(rng.integers(len(index))); e = index[j]; want = rng.uniform(*bank["size"]); s = want / e["size"][0]
            if s > MOST: s = MOST
            if s * e["size"][0] < .6 * bank["size"][0]: continue
            fl = bool(rng.integers(2)); l = np.array(e["lit"]) * [-1 if fl else 1, 1]; to = np.array(light) - [x, y]
            turn = np.degrees(np.arctan2(to[1], to[0]) - np.arctan2(l[1], l[0])); turn = (turn + 180) % 360 - 180; rot = float(np.clip(turn, -55, 55))       # clouds may lean, not stand on their heads
            same = [u for u in used + out if u["j"] == j]; near = min([np.hypot(u["x"] - x, u["y"] - y) for u in same], default=9e9)
            twin = any(u["flip"] == fl and abs(u["rot"] - rot) < 25 for u in same)
            cost = abs(turn - rot) / 60 + (3 if near < 700 else 0) + (1.5 if twin else 0) + .5 * len(same) + rng.uniform(0, .4)
            if best is None or cost < best[0]: best = (cost, dict(j=j, x=float(x), y=float(y), scale=float(s), rot=rot, flip=fl, w=s * e["size"][0]))
        if best: out.append(best[1])
    return sorted(out, key=lambda u: np.hypot(u["x"] - light[0], u["y"] - light[1]))             # nearest the light first, so lit tops overlap dark bases behind


def ramp(t, cols):
    return np.dstack([np.interp(t, (0, .5, 1), [c[i] for c in cols]) for i in (2, 1, 0)]).astype("f4")


def bank(b, items, folder, index, size, light, rng):
    W, H = size; lo, mi, hi, soft, air = BANDS[b.get("band", "mid")]; col, A = np.zeros((H, W, 3), "f4"), np.zeros((H, W), "f4"); yy, xx = np.mgrid[0:H, 0:W].astype("f4"); dis = b.get("dissolve", .5)
    for u in items:
        i = cv2.imread(os.path.join(folder, index[u["j"]]["file"]), -1).astype("f4") / 255; i = i[:, ::-1] if u["flip"] else i; h, w = i.shape[:2]
        if u["scale"] < .7: i = cv2.GaussianBlur(i, (0, 0), .35 / u["scale"])
        M = cv2.getRotationMatrix2D((w / 2, h / 2), -u["rot"], u["scale"]); M[:, 2] += [u["x"] - w / 2, u["y"] - h / 2]
        r = int(np.hypot(w, h) * u["scale"] / 2) + 6; x0, y0, x1, y1 = max(int(u["x"]) - r, 0), max(int(u["y"]) - r, 0), min(int(u["x"]) + r, W), min(int(u["y"]) + r, H)
        if x1 <= x0 or y1 <= y0: continue
        M[:, 2] -= [x0, y0]; z = (x1 - x0, y1 - y0); s = np.s_[y0:y1, x0:x1]; t = cv2.warpAffine(i[..., 0], M, z, flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE).clip(0, 1); a = cv2.warpAffine(i[..., 3], M, z, flags=cv2.INTER_LINEAR)
        to = np.array(light) - [u["x"], u["y"]]; to = to / (np.linalg.norm(to) + 1e-6); q = ((xx[s] - u["x"]) * to[0] + (yy[s] - u["y"]) * to[1]) / (u["w"] * .5)      # 1 on the side to the light, -1 away
        t = np.clip(t * (1 + .22 * np.clip(q, -1, 1)), 0, None); t = np.where(t > .8, .8 + .2 * (1 - np.exp(-(t - .8) / .2)), t)
        t = t * (1 - .25 * smooth(.1, .9, A[s]) * (1 - a))
        col[s] = ramp(t, (lo, mi, hi)) * a[..., None] + col[s] * (1 - a[..., None]); A[s] = a + A[s] * (1 - a)
    c = col / np.maximum(A, .004)[..., None]; c = c * (1 - air) + np.float32([150, 140, 128])[None, None] * air; o = np.dstack([c, A * 255]).clip(0, 255)
    if soft: o[..., :3] *= o[..., 3:] / 255; o = cv2.GaussianBlur(o, (0, 0), soft); o[..., :3] /= np.maximum(o[..., 3:] / 255, .004)
    return o.clip(0, 255).round().astype("u1")


def build(folder, spec, out):
    index = json.load(open(os.path.join(folder, "lobes.json"))); rng = np.random.default_rng(spec.get("seed", 1)); used = []; os.makedirs(out, exist_ok=True); plan = {}
    for b in spec["banks"]: plan[b["name"]] = arrange(b, index, spec["light"], rng, used); used += plan[b["name"]]
    for b in spec["banks"]: cv2.imwrite(os.path.join(out, b["name"] + ".png"), bank(b, plan[b["name"]], folder, index, spec["canvas"], spec["light"], rng))
    json.dump(plan, open(os.path.join(out, "clouds.json"), "w"), indent=1); return plan


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = ap.add_subparsers(dest="c", required=True)
    a = s.add_parser("sky"); a.add_argument("sky"); a.add_argument("npy"); a.add_argument("chart")
    a = s.add_parser("lobes"); a.add_argument("npy"); a.add_argument("folder"); a.add_argument("pick", nargs="+")
    a = s.add_parser("bank"); a.add_argument("folder"); a.add_argument("spec"); a.add_argument("out"); v = ap.parse_args([" " + x if x[:1] == "-" and x[1:2].isdigit() else x for x in sys.argv[1:]])
    if v.c == "sky": chart(pano.upper(v.sky, v.npy), v.chart); print("look at", v.chart)
    elif v.c == "lobes": print(len(lobes(v.npy, [[float(x) for x in p.split(",")] for p in v.pick], v.folder)), "clouds in", v.folder)
    else: print({k: len(q) for k, q in build(v.folder, json.load(open(v.spec)), v.out).items()})
