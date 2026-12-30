"""Build the poster from scene.json: a quick picture, or the layered PhotoCraft file. Both come from one list of layers.

  python comp.py PROJECT preview [OUT.png]          half size, a few seconds once the shapes are cached
  python comp.py PROJECT build NAME                 out/NAME.pcraft, .psd and .png, with live type and editable light

Besides what scene.py reads, scene.json may hold
  base      [r,g,b] behind everything.   air  how much the light source lights the air, 0 to 1; low on a clear or dark night
  looks     group: {ambient, gain, tint [r,g,b], sat, contrast}   how each group takes the light; ambient is before any light
  elements  place: {scale, at [x,y] of the centre, rot, flip, crop [x,y,w,h], fade [from y, to y]}   file may then be any size
            emits: true for sparks and flares (Screen). through: 0-1 for smoke, how much light passes. soft: blur in pixels.
            opacity. lettering: true if the photo shows words or a crest: it is then never mirrored.
  type      {name, text, font (family), file (font file), axes {"wght": 500}, size, at [x, baseline], align, color, track, z, opacity}
            z decides what passes in front of the letters. word: the whole word, if text is only a piece of it. opacity 0: live type kept under a picture of it.
Every light is its own layer, so it can be turned down or painted out by hand. The photo under it is untouched.
"""
import argparse, glob, json, os, sys, threading
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
import finish
from plan import load, store
from scene import S, Scene

LOOKS = {"clouds": dict(ambient=.2, gain=.62), "frame": dict(ambient=.16, gain=.5), "figures": dict(ambient=.34, gain=.75), "heroes": dict(ambient=.7, gain=.9), "effects": dict(ambient=.1, gain=1.0), "back": dict(ambient=.5, gain=.5)}
UP = {"face": 1.5, "heroes": 1.5}                                # everything else may grow 1.25 times at most


def place(p, e, W, H):
    """Put one cutout on the canvas. Returns the path of a canvas-sized file, made again only when something changed."""
    q = e["place"]; src = os.path.join(p, os.path.expanduser(e["file"])); look = {k: e["_look"][k] for k in ("sat", "contrast") if k in e["_look"]}
    out = os.path.join(p, "work/layers", e["name"] + ".png"); tag = json.dumps([q, look, e.get("soft"), os.path.getmtime(src), os.path.getsize(src), W, H]); t = out + ".json"
    if os.path.exists(out) and os.path.exists(t) and open(t).read() == tag: return out
    s = q.get("scale", 1); lim = UP.get(e.get("group"), 1.25)
    if s > lim: print(f'{e["name"]} is enlarged {s:.2f} times; the limit is {lim}. Find a larger photo.')
    if q.get("flip") and e.get("lettering"): raise SystemExit(f'{e["name"]} shows lettering or a crest and must not be mirrored')
    i = cv2.imread(src, -1)
    if i is None: raise SystemExit(f"cannot read {src}")
    if i.ndim == 2: i = cv2.cvtColor(i, cv2.COLOR_GRAY2BGR)
    if i.shape[2] == 3: i = np.dstack([i, np.full(i.shape[:2], 255, "u1")])
    if q.get("crop"): x, y, w, h = q["crop"]; i = i[y:y + h, x:x + w]
    if q.get("flip"): i = i[:, ::-1]
    i = i.astype("f4"); i[..., :3] *= i[..., 3:] / 255
    if s < .5: k = 2 ** int(np.log2(1 / s)); i = cv2.resize(i, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA); s *= k          # shrink in steps, or fine detail turns to glitter
    h, w = i.shape[:2]; M = cv2.getRotationMatrix2D((w / 2, h / 2), q.get("rot", 0), s); M[:, 2] += [q["at"][0] - w / 2, q["at"][1] - h / 2]
    o = cv2.warpAffine(i, M, (W, H), flags=cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA if s < .7 else cv2.INTER_LINEAR).clip(0, 255)
    if e.get("soft"): o = cv2.GaussianBlur(o, (0, 0), e["soft"])
    c = o[..., :3] / np.maximum(o[..., 3:] / 255, .004)
    if look.get("sat") is not None: g = c @ np.float32([.114, .587, .299]); c = g[..., None] + (c - g[..., None]) * look["sat"]
    if look.get("contrast") is not None: c = 118 + (c - 118) * look["contrast"]
    a = o[..., 3]
    if q.get("fade"): y0, y1 = q["fade"]; a = a * np.clip((y1 - np.arange(H)) / (y1 - y0), 0, 1)[:, None]
    os.makedirs(os.path.dirname(out), exist_ok=True); cv2.imwrite(out, np.dstack([c, a]).clip(0, 255).round().astype("u1"), [cv2.IMWRITE_PNG_COMPRESSION, 1]); open(t, "w").write(tag); return out


def font(p, t):
    """The font file with its axes set by name, exactly as PhotoCraft gets them."""
    from PIL import ImageFont
    f = ImageFont.truetype(os.path.join(p, os.path.expanduser(t["file"])), t["size"], layout_engine=ImageFont.Layout.BASIC)
    if t.get("axes"):
        tag = {"weight": "wght", "width": "wdth", "optical size": "opsz", "slant": "slnt", "italic": "ital", "grade": "GRAD"}; a = [(tag.get(q["name"].decode().lower(), q["name"].decode()), q["default"]) for q in f.get_variation_axes()]
        if set(t["axes"]) - {k for k, _ in a}: raise SystemExit(f'{t["font"]} has the axes {", ".join(k for k, _ in a)}')
        f.set_variation_by_axes([t["axes"].get(k, d) for k, d in a])
    return f


def letters(p, t, W, H):
    """The type as a mask, for the preview and for typecheck.py."""
    from PIL import Image, ImageDraw
    f = font(p, t)
    tr = t.get("track", 0) / 1000 * t["size"]; w = f.getlength(t["text"]) if not tr else sum(f.getlength(c) + tr for c in t["text"]) - tr; x = t["at"][0] - {"center": w / 2, "left": 0, "right": w}[t.get("align", "center")]
    im = Image.new("L", (W, H), 0); d = ImageDraw.Draw(im)
    if not tr: d.text((x, t["at"][1]), t["text"], font=f, fill=255, anchor="ls")
    else:
        for c in t["text"]: d.text((x, t["at"][1]), c, font=f, fill=255, anchor="ls"); x += f.getlength(c) + tr
    return np.asarray(im)


def differs(seen, made, limit=12):
    """Places where the layered file is not the picture that was approved. The average hides a ghosted word; the worst spot does not."""
    h, w = seen.shape[:2]; k = made.shape[1] / w; B = lambda a: cv2.GaussianBlur(a.astype("f4"), (0, 0), w / 400)
    d = np.abs(B(seen) - B(cv2.resize(made, (w, h), interpolation=cv2.INTER_AREA))).max(2); n, _, st, _ = cv2.connectedComponentsWithStats((d > limit).astype("u1"))
    return [f"the file differs from the preview at [{int(x * k)}, {int(y * k)}], {int(a * k)} x {int(b * k)} px: look there at 100 %" for x, y, a, b, s in sorted(st[1:].tolist(), key=lambda s: -s[4])[:4] if s > (w / 200) ** 2]


class Comp:
    def __init__(self, project):
        self.p = os.path.abspath(project); q = load(project, "scene.json"); self.q = q; W, H = q["canvas"]
        self.look = lambda e: {**LOOKS.get(e.get("group"), LOOKS["figures"]), **q.get("looks", {}).get(e.get("group"), {}), **e.get("look", {})}
        for e in q["elements"]: e["_look"] = self.look(e)
        with ThreadPoolExecutor(4) as ex: files = list(ex.map(lambda e: place(self.p, e, W, H) if e.get("place") else None, q["elements"]))
        self.s = Scene(project); self._m = None
        for e, f in zip(self.s.el, files):
            if f: e["file"] = f
        self.emit = [e for e in self.s.el if e.get("emits")]; self.s.el = [e for e in self.s.el if not e.get("emits")]         # what gives light neither takes light nor casts shadow

    def layers(self):
        """Back to front: (group, name, kind, picture, blend). kind: base, photo, clip (on the photo below), over, type."""
        s = self.s; q = self.q; d = s.dial; h, w = s.H // S, s.W // S; key = next(iter(s.lights.values())); col = np.float32(key["colour"])
        one = threading.Lock()
        def maps_of(e):                                                                    # half precision, and the shape is let go: this is most of the memory
            with one: s.shape(e)                                                            # one at a time: it may load the depth model
            m, sh = s.maps(e); s._f.pop(e["name"], None); return {k: v.astype("f2") for k, v in m.items()}, sh.astype("f2")
        if self._m is None:                                                                # a build goes through the layers twice; light is worked out once
            with ThreadPoolExecutor(3) as ex: self._m = dict(zip([e["name"] for e in s.el], ex.map(maps_of, s.el)))
        maps = self._m
        core, wide = s.source(); yy, xx = np.mgrid[0:h, 0:w].astype("f4"); g = lambda v: np.clip(v, 0, 1) ** (1 / 2.2)
        yield "00 BASE", "Base colour", "base", np.ones((h, w, 3), "f4") * np.float32(q.get("base", [20, 30, 52])) / 255, "Normal"
        yield "00 BASE", "Air around the light", "over", g(wide[..., None] * col * .6 * q.get("air", .6)), "Screen"
        put = False; todo = sorted(s.el + self.emit + [dict(t, _type=1) for t in q.get("type", [])], key=lambda e: e["z"])
        for n, e in enumerate(todo, 1):
            if not put and e["z"] >= min(0, key["z"]): yield "LIGHT", "Light source and rays", "over", g(core[..., None] * col), "Screen"; put = True
            G = f'{n:02d} {e["name"].upper()}'
            if e.get("_type"): yield G, e["name"], "type", e, "Normal"; continue
            if e.get("emits"): yield G, e["name"], "over", self.full(e), "Screen"; continue
            yield G, e["name"], "photo", self.full(e), "Normal"
            m, sh = maps[e["name"]]; m = {k: v.astype("f4") for k, v in m.items()}; sh = sh.astype("f4"); L = self.look(e); t = np.float32(L.get("tint", [.92, .97, 1.1] if e.get("group") != "heroes" else [1, 1, 1])); k = L["ambient"] * (1 - .7 * d("shadow_strength") * sh)[..., None] * t
            yield G, "Shade", "clip", g(k), "Multiply"
            k = np.clip(k, 1e-3, 1)
            for name, v in m.items():
                add = v[..., None] * s.strength(s.lights[name]) * np.float32(s.lights[name]["colour"]) * L["gain"]
                if add.max() < .01: continue
                k2 = k + add; yield G, "Light: " + name, "clip", np.clip(1 - (k / k2) ** (1 / 2.2), 0, .97), "Color Dodge"; k = k2
            if d("haze") > 0 and e["z"] < 0: yield G, "Haze", "clip", np.ones((h, w, 3), "f4") * np.float32([.42, .46, .55]) * d("haze") * min(-e["z"] / 900, .6), "Screen"
        yield "90 WHOLE PICTURE", "Glow over everything", "over", g(wide[..., None] * col * .1 * q.get("air", .6)), "Screen"
        r = np.hypot((xx / w - key["x"] / s.W) * .9, yy / h - key["y"] / s.H); yield "90 WHOLE PICTURE", "Darker corners", "over", np.repeat((1 - d("vignette") * .9 * np.clip((r - .35) / .55, 0, 1) ** 1.4)[..., None], 3, 2).astype("f4"), "Multiply"
        if d("finish") > 0:
            yield "95 FINISH", "Glow round the highlights", "halo", d("finish"), "Screen"
            for n, p, b in finish.layers((s.H, s.W), d("finish")): yield "95 FINISH", n, "over", p, b

    def full(self, e): return e

    def preview(self):
        s = self.s; h, w = s.H // S, s.W // S; im = None; hold = None
        def small(e): return np.asarray(s.rgba(e), "f4") / 255
        def drop(im, hold):
            if hold is None: return im
            c, a = hold; return im * (1 - a) + np.clip(c, 0, 1) * a
        def mix(b, p, blend): return b * p if blend == "Multiply" else 1 - (1 - b) * (1 - p) if blend == "Screen" else np.clip(b / np.maximum(1 - p, .02), 0, 1) if blend == "Color Dodge" else np.where(b < .5, 2 * b * p, 1 - 2 * (1 - b) * (1 - p)) if blend == "Overlay" else np.where(p < .5, b - (1 - 2 * p) * b * (1 - b), b + (2 * p - 1) * (np.where(b < .25, ((16 * b - 12) * b + 4) * b, np.sqrt(np.maximum(b, 0))) - b)) if blend == "Soft Light" else p
        for g, n, kind, p, blend in self.layers():
            if kind == "clip": hold = (mix(hold[0], p, blend), hold[1]); continue
            im = drop(im, hold); hold = None
            if kind == "base": im = p
            elif kind == "photo": r = small(p); hold = (r[..., :3], r[..., 3:] * p.get("opacity", 1))
            elif kind == "type":
                a = cv2.resize(letters(self.p, p, s.W, s.H), (w, h), interpolation=cv2.INTER_AREA)[..., None] / 255. * p.get("opacity", 1); c = np.float32([int(p.get("color", "#f3e6c8")[i:i + 2], 16) for i in (1, 3, 5)]) / 255; im = im * (1 - a) + c * a
            else:
                if isinstance(p, dict): r = small(p); p = r[..., :3] * r[..., 3:] * p.get("opacity", 1)
                if kind == "halo": p = self.halo = finish.halation(im, p)
                if p.shape[0] != h: p = cv2.resize(p, (w, h), interpolation=cv2.INTER_AREA)
                im = mix(im, p, blend)
        return (np.clip(drop(im, hold), 0, 1) * 255).round().astype("u1")

    def build(self, name):
        from pc import PC
        seen = self.preview()                                           # the highlight glow is taken from the picture itself, and the file is compared with it
        d0 = os.path.join(self.p, "work/build"); os.makedirs(d0, exist_ok=True); s = self.s
        near = None
        def paint(f, p, blend, near):
            o = np.full((s.H, s.W, 3), 255 if blend == "Multiply" else 0, "u1"); x, y, w, h = cv2.boundingRect(near.astype("u1")) if blend else (0, 0, s.W, s.H)          # a clipped layer shows only on its element; blank elsewhere, the file is a third of the size
            if w:
                M = np.float32([[p.shape[1] / s.W, 0, (x + .5) * p.shape[1] / s.W - .5], [0, p.shape[0] / s.H, (y + .5) * p.shape[0] / s.H - .5]])
                q = cv2.warpAffine(p.astype("f4"), M, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE) * 255; q += np.random.default_rng(int(f[-7:-4])).random((h, w, 1), "f4") - .5          # a little noise, or smooth light shows steps
                q = q.clip(0, 255).round().astype("u1")[..., ::-1]; o[y:y + h, x:x + w] = np.where(near[y:y + h, x:x + w, None], q, o[y:y + h, x:x + w]) if blend else q
            cv2.imwrite(os.path.join(self.p, f), o, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        def write(i, p, blend=None):
            f = f"work/build/{i:03d}.png"; jobs.append(ex.submit(paint, f, p, blend, near))
            if len(jobs) > 5: jobs.pop(0).result()                                              # never more than a few pictures waiting in memory
            return f
        def rel(f): return os.path.relpath(os.path.join(self.p, os.path.expanduser(f)), self.p)
        for f in glob.glob(d0 + "/*.png"): os.remove(f)
        jobs = []
        with PC(self.p) as d, ThreadPoolExecutor(3) as ex:
            d.new(s.W, s.H); group, todo = None, []
            def flush():
                if not todo: return
                while jobs: jobs.pop(0).result()
                with d.group(group): [f() for f in todo]
                todo.clear()
            for i, (g, n, kind, p, blend) in enumerate(self.layers()):
                if g != group: flush(); group = g
                if kind == "halo": p = self.halo
                if kind == "photo": near = cv2.dilate(cv2.resize(np.asarray(s.rgba(p))[..., 3], (s.W, s.H)), np.ones((9, 9))) > 0
                if kind == "photo" or isinstance(p, dict) and kind == "over":
                    f = rel(p["file"])
                    if f.startswith(".."):                                          # PhotoCraft only reads inside the project
                        import shutil; shutil.copy(os.path.join(self.p, f), os.path.join(self.p, f"work/build/{i:03d}.png")); f = f"work/build/{i:03d}.png"
                    todo.append(lambda f=f, n=n, p=p, b=blend, k=kind: d.image(f, n, blend=b, opacity=p.get("opacity"), mask=k == "photo"))
                elif kind == "type":
                    # PhotoCraft counts the space after the last letter when it centres tracked text; letters() does not
                    todo.append(lambda p=p: d.x("type.create", x=p["at"][0] + p.get("track", 0) / 1000 * p["size"] * {"center": .5, "right": 1}.get(p.get("align", "center"), 0), y=p["at"][1], text=p["text"], align=p.get("align", "center"), name=p["name"], font=p["font"], size=p["size"], color=p.get("color", "#f3e6c8"), **({"tracking": p["track"]} if p.get("track") else {}), **({"variations": p["axes"]} if p.get("axes") else {}), **({"italic": True} if p.get("italic") else {}), **p.get("photocraft", {})))
                    if p.get("opacity") is not None: todo.append(lambda p=p: d.x("layer.setProps", opacity=p["opacity"]))
                else: todo.append(lambda f=write(i, p, blend if kind == "clip" else None), n=n, b=blend, k=kind: d.image(f, n, blend=b, clip=k == "clip"))
            flush(); d.polish(); warn = []
            for x in (".pcraft", ".psd", ".png"): r = d.save(f"out/{name}{x}"); warn += [f"{x}: {t}" for t in (r or {}).get("warnings") or [] if x != ".png"]          # a PNG is flat by nature
        for f in glob.glob(d0 + "/*.png"): os.remove(f)                                       # only what this build made
        warn += differs(seen, cv2.imread(os.path.join(self.p, f"out/{name}.png"))[..., 2::-1])
        self.keep(name); return [f"out/{name}{x}" for x in (".pcraft", ".psd", ".png")], warn

    def keep(self, name, last=3):
        """Layered files are large (0.3 GB, the PSD more): keep the last three .pcraft and the last PSD, both of the approved one, and the PNG of every round. Only files made here."""
        made = [n for n in load(self.p, "work/builds.json", []) if n != name] + [name]; ok = os.path.basename(str(load(self.p, "plan.json", {}).get("approved_comp", "")))
        for x, k in ((".pcraft", last), (".psd", 1)):
            for n in made[:-k]:
                if n + ".png" == ok: continue
                f = os.path.join(self.p, "out", n + x)
                if os.path.exists(f): os.remove(f)
        store(self.p, "work/builds.json", made)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("project"); ap.add_argument("do", choices=["preview", "build"]); ap.add_argument("name", nargs="?"); v = ap.parse_args(); c = Comp(v.project)
    if v.do == "preview": f = v.name or os.path.join(v.project, "out/preview.png"); os.makedirs(os.path.dirname(os.path.abspath(f)), exist_ok=True); cv2.imwrite(f, c.preview()[..., ::-1]); print("look at", f)
    else:
        if not v.name: sys.exit("give the build a name")
        f, w = c.build(v.name); print("\n".join(f)); [print("warning", x) for x in dict.fromkeys(w)]
