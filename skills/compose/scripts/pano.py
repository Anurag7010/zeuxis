"""Render a flat view from a sky panorama (equirectangular .hdr or .jpg), and say where the sun is in that view.

  python pano.py sky.hdr out.png --yaw 120 --pitch 20 --fov 60 --size 2700x2000 [--exposure 0.5]
  python pano.py sky.hdr                          print the sun's direction and the best yaw for light from each side

yaw turns right, pitch looks up, both in degrees; yaw 0 is the middle of the panorama. The light vector printed for a
view is x right, y down, z towards the camera, the same as scene.json. Nothing is invented: every pixel is resampled.
"""
import argparse, json, os
import cv2
import numpy as np


def read(f):
    im = cv2.imread(f, cv2.IMREAD_ANYDEPTH | cv2.IMREAD_COLOR)
    if im is None: raise SystemExit(f"cannot read {f}")
    return im if im.dtype == np.float32 else (im.astype("f4") / 255) ** 2.2


def upper(src, dst):
    """The sky half of an .hdr as half floats, readable in parts: a 16k .hdr needs 1.6 GB of memory, so do it once."""
    im = read(src); t = f"{dst}.{os.getpid()}.npy"; np.save(t, np.minimum(im[:im.shape[0] // 2], 6e4).astype("f2")); os.replace(t, dst); return dst


def flat(sky, yaw, pitch, fov, w):
    """Square view in linear light from a file made by upper(), reading only the part it needs. Below the horizon is black."""
    h, W = sky.shape[:2]; f = w / 2 / np.tan(np.radians(fov) / 2); B = basis(yaw, pitch).astype("f4"); y, x = (np.mgrid[0:w, 0:w].astype("f4") - w / 2 + .5) / f
    d = x[..., None] * B[0] + y[..., None] * B[1] - B[2]; d /= np.linalg.norm(d, axis=2, keepdims=True)
    lon = np.arctan2(d[..., 0], -d[..., 2]) - np.radians(yaw); u = (((lon + np.pi) % (2 * np.pi)) - np.pi) / (2 * np.pi) * W; v = (np.arcsin(np.clip(d[..., 1], -1, 1)) / np.pi + .5) * 2 * h - .5
    c = (yaw / 360 + .5) * W - .5; u0 = int(np.floor(u.min() + c)) - 3; n = int(np.ceil(np.ptp(u))) + 8; r0, r1 = max(int(v.min()) - 3, 0), min(int(v.max()) + 4, h)
    part = np.asarray(sky[r0:r1])[:, np.arange(u0, u0 + n) % W].astype("f4")
    return cv2.remap(part, (u + c - u0).astype("f4"), (v - r0).astype("f4"), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)


def sun(im):
    """Direction of the brightest spot as (yaw, pitch) in degrees, and how far it outshines the sky."""
    s = cv2.GaussianBlur(cv2.resize(im, (720, 360), interpolation=cv2.INTER_AREA).max(2), (0, 0), 1.5)[:190]      # above the horizon only
    y, x = np.unravel_index(s.argmax(), s.shape)
    return x / 2 - 180, 90 - y / 2, float(s.max() / (np.median(s) + 1e-6))


def vec(yaw, pitch):
    a, b = np.radians(yaw), np.radians(pitch)
    return np.array([np.sin(a) * np.cos(b), -np.sin(b), -np.cos(a) * np.cos(b)])             # x right, y down, -z into the picture


def basis(yaw, pitch):
    f = vec(yaw, pitch); r = np.cross([0, 1.0, 0], -f); r /= np.linalg.norm(r)
    return np.stack([r, np.cross(-f, r), -f])                                               # rows: right, down, back


def light_in_view(s, yaw, pitch):
    return basis(yaw, pitch) @ vec(*s[:2])


def view(im, yaw, pitch, fov, size, exposure=0):
    w, h = size; H, W = im.shape[:2]; f = w / 2 / np.tan(np.radians(fov) / 2)
    B = basis(yaw, pitch).astype("f4")
    x, y = np.meshgrid((np.arange(w, dtype="f4") - w / 2 + .5) / f, (np.arange(h, dtype="f4") - h / 2 + .5) / f)
    d = x[..., None] * B[0] + y[..., None] * B[1] - B[2]
    d /= np.linalg.norm(d, axis=2, keepdims=True)
    u = (np.arctan2(d[..., 0], -d[..., 2]) / (2 * np.pi) + .5) * W - .5
    v = (np.arcsin(np.clip(d[..., 1], -1, 1)) / np.pi + .5) * H - .5
    o = cv2.remap(im, u.astype("f4"), v.astype("f4"), cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP).clip(0)
    o = o / (np.percentile(o.max(2), 97) + 1e-6) * 2 ** exposure
    o = np.where(o < .8, o, .8 + .2 * (1 - np.exp(-(o - .8) / .2)))                          # roll the highlights off softly
    return (np.clip(o, 0, 1) ** (1 / 2.2) * 255).round().astype("u1")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pano"); ap.add_argument("out", nargs="?"); ap.add_argument("--yaw", type=float, default=0); ap.add_argument("--pitch", type=float, default=15)
    ap.add_argument("--fov", type=float, default=60); ap.add_argument("--size", default="2700x2000"); ap.add_argument("--exposure", type=float, default=0)
    a = ap.parse_args(); im = read(a.pano); s = sun(im)
    print(f"sun at yaw {s[0]:.0f}, pitch {s[1]:.0f} ({s[2]:.0f} times the sky); light from the left: --yaw {(s[0] + 270) % 360 - 180:.0f}, from the right: --yaw {(s[0] + 90) % 360 - 180:.0f}, from behind the camera: --yaw {s[0] % 360 - 180:.0f}")
    if a.out:
        w, h = map(int, a.size.split("x")); up = w / (im.shape[1] * a.fov / 360)
        cv2.imwrite(a.out, view(im, a.yaw, a.pitch, a.fov, (w, h), a.exposure))
        L = light_in_view(s, a.yaw, a.pitch)
        json.dump({"pano": a.pano, "yaw": a.yaw, "pitch": a.pitch, "fov": a.fov, "light": [round(float(v), 3) for v in L]}, open(os.path.splitext(a.out)[0] + ".json", "w"))
        print(f"wrote {a.out}, light vector {np.round(L, 2).tolist()}, enlarged {up:.2f}x" + ("  TOO MUCH: use a larger panorama, a wider view or a smaller size" if up > 1.25 else ""))
