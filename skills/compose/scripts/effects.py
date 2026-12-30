"""Smoke, rain, dust, sparks and splashes, all photographed on black, made ready to stand in the scene.

  python effects.py key PHOTO OUT.png --as smoke [--crop x,y,w,h] [--grey]     smoke, fog, dust, rain, water: catch the scene's light
  python effects.py key PHOTO OUT.png --as sparks [--crop ...]                 sparks, embers, flares: give light, added as Screen
  python effects.py sheet OUT.png KEYED.png flip:KEYED2.png [--scale 1 --count 12 --seed 1]    fill the canvas with rain or snow; flip: so all lean one way
  python effects.py list                                                       the checked sources, with licence and checksum
  python effects.py fetch NAME PROJECT                                         download one, check it, write it in the ledger

In scene.json an effect is an element like any other. Give it a z, so what stands nearer hides it. Smoke-like ones need
"form": "puff", "thick": 0.3 and "through": 0.7 (light passes through them). Sparks need "emits": true.
Use an effect twice, small and dim behind the subject and large and soft in front, never one sheet over everything.
"""
import argparse, json, os, sys
import cv2
import numpy as np

LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../references/effects.json")


def key(im, kind, grey=False, fine=0, round_=False):
    """RGBA. The black the photo was taken on becomes transparent; nothing is painted."""
    f = im[..., :3].astype("f4") / 255; H, W = f.shape[:2]; b = max(6, H // 40)
    if fine:                                                        # rain in front of a street: keep the streaks and their colour, drop the street
        v = f.max(2); t = v - cv2.GaussianBlur(cv2.erode(v, np.ones((3, 3))), (0, 0), fine); t = np.clip(t / max(np.percentile(t, 99.7), .05) - (.2 if kind == "sparks" else 0), 0, 1); f = f * (t / np.maximum(v, 1e-3))[..., None]
    rim = np.concatenate([f[:b].reshape(-1, 3), f[:, :b].reshape(-1, 3), f[:, -b:].reshape(-1, 3)]); black = np.percentile(rim, 30 if kind == "sparks" else 40, axis=0)
    f = np.clip((f - black - .012) / (1 - black - .012), 0, 1); v = f.max(2); yy, xx = np.mgrid[0:H, 0:W]
    edge = np.clip(np.minimum(np.minimum(xx, W - 1 - xx) / (W * .07), np.minimum(yy, H - 1 - yy) / (H * .07)), 0, 1); edge = edge * edge * (3 - 2 * edge)   # no photo edge may show
    if round_: t = np.clip((1.05 - np.hypot(xx / W * 2 - 1, yy / H * 2 - 1)) / .55, 0, 1); edge = edge * t * t * (3 - 2 * t)          # part of a larger cloud of smoke: let it die away in a round
    if kind == "sparks": return (np.dstack([f * edge[..., None], np.ones((H, W))]) * 255).round().astype("u1")
    a = np.clip(v / max(np.percentile(v[v > .02], 99.5) if (v > .02).any() else 1, .2), 0, 1); c = f / np.maximum(v, 1e-3)[..., None]
    if grey: c = np.repeat(c.mean(2, keepdims=True), 3, 2) * 0 + .86
    c = c * (.55 + .45 * a[..., None]); return (np.dstack([c, a * edge]) * 255).round().astype("u1")


def sheet(files, size, scale, count, seed=1, lean=6):
    """Fill a canvas with one effect from several keyed crops, scattered so that nothing repeats in a pattern."""
    W, H = size; rng = np.random.default_rng(seed); out = np.zeros((H, W, 4), "f4"); n = int(np.ceil(np.sqrt(count * W / H))); m = int(np.ceil(count / n)); im = [(cv2.imread(f.removeprefix("flip:"), -1).astype("f4")[:, ::-1 if f.startswith("flip:") else 1]) for f in files]
    fade = lambda n: np.sin(np.pi * (np.arange(n) + .5) / n) ** 1.5; im = [np.dstack([i[..., :3], i[..., 3] * np.outer(fade(i.shape[0]), fade(i.shape[1]))]) for i in im]          # a crop dies away over its whole width, or dense streaks show its square
    for k in range(n * m):
        i = im[k % len(im)]; i = i * np.dstack([i[..., 3:] / 255] * 3 + [np.ones(i.shape[:2])]); h, w = i.shape[:2]; M = cv2.getRotationMatrix2D((w / 2, h / 2), rng.uniform(-lean, lean), scale * rng.uniform(.8, 1)); M[:, 2] += [(k % n + rng.uniform(.2, .8)) * W / n - w / 2, (k // n + rng.uniform(.2, .8)) * H / m - h / 2]
        out = np.maximum(out, cv2.warpAffine(i, M, (W, H), flags=cv2.INTER_LINEAR))
    out[..., :3] /= np.maximum(out[..., 3:] / 255, .004); return out.clip(0, 255).round().astype("u1")


def fetch(name, project):
    import find, net
    q = json.load(open(LIST))["effects"][name]; f = f"assets/src/{name}{os.path.splitext(q['url'].split('?')[0])[1].lower()}"; h = net.fetch(q["url"], os.path.join(project, f))
    if h != q["sha256"]: os.remove(os.path.join(project, f)); raise SystemExit(f"{name}: the file at the source has changed since it was checked; look at it again before use")
    find.record(project, name, file=f, title=q["title"], author=q["author"], licence=q["licence"], page=q["page"], w=q["w"], h=q["h"], sha256=h); return f


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = ap.add_subparsers(dest="c", required=True)
    a = s.add_parser("key"); a.add_argument("photo"); a.add_argument("out"); a.add_argument("--as", dest="kind", choices=["smoke", "sparks"], required=True); a.add_argument("--crop"); a.add_argument("--grey", action="store_true"); a.add_argument("--round", action="store_true", help="for a crop out of the middle of smoke or fog"); a.add_argument("--fine", type=float, default=0, help="keep only detail smaller than this many pixels: rain, snow")
    a = s.add_parser("sheet"); a.add_argument("out"); a.add_argument("files", nargs="+"); a.add_argument("--size", default="2400x3000"); a.add_argument("--scale", type=float, default=1); a.add_argument("--count", type=int, default=12); a.add_argument("--seed", type=int, default=1)
    s.add_parser("list"); a = s.add_parser("fetch"); a.add_argument("name"); a.add_argument("project"); v = ap.parse_args()
    if v.c == "key":
        im = cv2.imread(v.photo)
        if im is None: sys.exit(f"cannot read {v.photo}")
        if v.crop: x, y, w, h = map(int, v.crop.split(",")); im = im[y:y + h, x:x + w]
        cv2.imwrite(v.out, key(im, v.kind, v.grey, v.fine, v.round)); print("look at", v.out)
    elif v.c == "sheet": cv2.imwrite(v.out, sheet(v.files, [int(x) for x in v.size.split("x")], v.scale, v.count, v.seed)); print("look at", v.out)
    elif v.c == "list":
        d = json.load(open(LIST)); [print(f'{k:16} {q["what"]:44} {q["w"]}x{q["h"]}  {q["licence"]:14} {q["page"]}') for k, q in d["effects"].items()]; print("missing:", "; ".join(d["missing"]))
    else: print(fetch(v.name, v.project))
