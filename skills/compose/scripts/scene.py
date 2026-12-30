"""One set of lights for the whole poster. scene.json holds where the lights and the elements are; dials.json how strong.

  python scene.py PROJECT check              depth order and what each light can and cannot do
  python scene.py PROJECT grey OUT.png       everything in mid-grey under the lights: is the light obvious? Look first.
  python scene.py PROJECT maps [NAME ...]    write maps/NAME_LIGHT.png and maps/NAME_shadow.png for the build

scene.json
  canvas    [2400, 3000]
  lights    name: {x, y, z, size, reach, colour [r,g,b], strength, dial, on: [groups, or leave out for all]}
  elements  from back to front: {name, file, z, form: puff|depth|flat, group, thick}
            file is a canvas-sized cutout, z is its distance towards the viewer in pixels; the frame is 0.
A light behind an element (smaller z) only reaches its edges. So use two at the same x,y: a small strong one behind the
heroes for rims, rays and shadows on the frame, and a large weak one in front of them for soft light on faces.
Maps are white with the light in the alpha: use them as masks on adjustment layers. The photo is never repainted.
"""
import argparse, os, sys
import cv2
import numpy as np
import dials
from form import form
from plan import load

S = 2                                                            # maps are worked out at half size; light has no finer detail


def lit(light, z, h, n, fall=.4, through=0, at=(0, 0)):
    """How much of a light reaches each point: angle to the light, softened by its size, and distance. at: (y, x) of the first pixel, for a part of the canvas."""
    H, W = h.shape; yy, xx = np.mgrid[at[0]:at[0] + H, at[1]:at[1] + W].astype("f4") * S
    v = np.dstack([light["x"] - xx, light["y"] - yy, light["z"] - (z + h * S)]); d = np.linalg.norm(v, axis=2) + 1e-3
    wrap = np.clip(light["size"] / (2 * d), 0, .7); lam = np.clip(((n * v).sum(2) / d + wrap) / (1 + wrap), 0, 1); lam = lam * (1 - through) + .6 * through      # smoke is lit from any side
    return lam / (1 + (d / (light["reach"] / (.35 + 1.6 * fall))) ** 2)


def shadow(light, z, casters, box=None):
    """Shadow on a plane at z of things between it and the light. Grows and softens with distance, as a lamp's does.
    box: (y0, y1, x0, x1), the only part that is needed; the rest stays empty."""
    out = None
    for a, zc in casters:
        if out is None: out = np.zeros(a.shape, "f4")
        if not light["z"] > zc > z: continue
        k = (light["z"] - z) / (light["z"] - zc); k = min(k, 4); M = np.float32([[k, 0, (1 - k) * light["x"] / S], [0, k, (1 - k) * light["y"] / S]])
        soft = np.clip(light["size"] * (zc - z) / (light["z"] - zc) / S * .5, 1, 60)
        y0, y1, x0, x1 = box or (0, a.shape[0], 0, a.shape[1]); g = int(np.ceil(3 * soft)); q = max(1, int(soft / 4))           # a wide blur has no fine detail: work it out on a smaller picture
        Y0, Y1, X0, X1 = max(y0 - g, 0), min(y1 + g, a.shape[0]), max(x0 - g, 0), min(x1 + g, a.shape[1]); M[:, 2] -= [X0, Y0]
        t = cv2.warpAffine(a, M, (X1 - X0, Y1 - Y0), flags=cv2.INTER_LINEAR)
        if not t.any(): continue
        if q > 1: t = cv2.resize(cv2.GaussianBlur(cv2.resize(t, None, fx=1 / q, fy=1 / q, interpolation=cv2.INTER_AREA), (0, 0), soft / q), (X1 - X0, Y1 - Y0), interpolation=cv2.INTER_LINEAR)
        else: t = cv2.GaussianBlur(t, (0, 0), soft)
        o = out[y0:y1, x0:x1]; np.maximum(o, t[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0], out=o)
    return out


def contact(z, casters, reach=140):
    """Tight darkening right beside whatever touches or overlaps this element, from every light at once."""
    out = None
    for a, zc in casters:
        if out is None: out = np.zeros(a.shape, "f4")
        if 0 < zc - z < reach * 3: out = np.maximum(out, cv2.GaussianBlur(a, (0, 0), 7) * (1 - .6 * min((zc - z) / (reach * 3), 1)))
    return out


def rays(light, clouds, blockers, seed=1):
    """Light shafts: brightness leaves the source and is stopped by what stands in the way, so no two rays are alike."""
    H, W = blockers.shape; c = (light["x"] / S, light["y"] / S); R = float(np.hypot(H, W)); N = 1440
    P = lambda a: cv2.warpPolar(a.astype("f4"), (int(R), N), c, R, cv2.WARP_POLAR_LINEAR | cv2.WARP_FILL_OUTLIERS)
    b, k = P(blockers), P(clouds); r = np.arange(int(R), dtype="f4") * S
    near = np.exp(-(r / (light["reach"] * .55)) ** 2)[None]                                 # only what is close to the source shapes the shafts
    T = np.exp(-np.cumsum((k * near * .02 + b * near * .01), 1)); a = T[:, -1:]; a = (a - np.percentile(a, 5)) / (np.ptp(np.percentile(a, [5, 95])) + 1e-3)
    p = T * (.35 + .65 * np.clip(a, 0, 1.2)) / (1 + (r[None] / (light["reach"] * .55)) ** 2)
    p = cv2.GaussianBlur(np.vstack([p[-60:], p, p[:60]]), (0, 0), 3, sigmaY=5)[60:-60]
    return np.clip(cv2.warpPolar(p, (W, H), c, R, cv2.WARP_POLAR_LINEAR | cv2.WARP_INVERSE_MAP | cv2.WARP_FILL_OUTLIERS), 0, 1)


def glow(light, H, W):
    """A small core in a very wide soft glow. Two parts: the core sits behind the heroes, the wide part spills over them."""
    yy, xx = np.mgrid[0:H, 0:W].astype("f4") * S; d = np.hypot(xx - light["x"], yy - light["y"]); s = light["size"]
    return np.exp(-(d / (s * .55)) ** 1.6), .55 * np.exp(-d / (s * 1.6)) + .35 * np.exp(-d / (s * 5))


class Scene:
    def __init__(self, project):
        self.p = project; q = load(project, "scene.json"); self.W, self.H = q["canvas"]; self.lights = q["lights"]; self.el = q["elements"]; d = load(project, "dials.json", {"dials": {}})["dials"]
        self.dial = lambda n: d[n]["value"] if n in d else (dials.STANDARD[n][0] if n in dials.STANDARD else 1.0)
        for l in self.lights.values():
            if l.get("dial") and l["dial"] not in dials.STANDARD: raise SystemExit(f'no dial called {l["dial"]}')
        self._a, self._f = {}, {}

    def alpha(self, e): return self.rgba(e)[..., 3].astype("f4") / 255

    def rgba(self, e):
        if e["name"] not in self._a:
            f = os.path.join(self.p, os.path.expanduser(e["file"])); i = cv2.imread(f, -1)
            if i is None: raise SystemExit(f"cannot read {f}")
            if i.shape[:2] != (self.H, self.W): raise SystemExit(f"{f} is not the size of the canvas")
            if i.shape[2] == 3: i = np.dstack([i, np.full(i.shape[:2], 255, "u1")])
            self._a[e["name"]] = cv2.cvtColor(cv2.resize(i, (self.W // S, self.H // S), interpolation=cv2.INTER_AREA), cv2.COLOR_BGRA2RGBA)
        return self._a[e["name"]]

    def shape(self, e):
        if e["name"] not in self._f:
            if e.get("form", "puff") == "flat": z = np.zeros((self.H // S, self.W // S), "f4"); n = np.dstack([z, z, z + 1])
            else:
                h, n = form(self.rgba(e), e.get("form", "puff")); t = e.get("thick", 1.0); z = h * t
                if t != 1: n = n * [t, t, 1]; n = (n / np.linalg.norm(n, axis=2, keepdims=True)).astype("f4")
            self._f[e["name"]] = z, n
        return self._f[e["name"]]

    def over(self, e): return [(self.alpha(o), o["z"]) for o in self.el if o["z"] > e["z"] and o.get("casts", o.get("group") != "effects")]

    def used(self, e): return {k: l for k, l in self.lights.items() if not l.get("on") or e.get("group") in l["on"]}

    def maps(self, e):
        """Light maps of one element, before dials, and its shadow. Changing a strength never changes a map."""
        z, n = self.shape(e); c = self.over(e); out = {}; none = np.zeros(z.shape, "f4"); x, y, w, h = cv2.boundingRect((self.rgba(e)[..., 3] > 0).astype("u1"))
        b = (max(y - 16, 0), min(y + h + 16, z.shape[0]), max(x - 16, 0), min(x + w + 16, z.shape[1])) if w else (0, 1, 0, 1); part = np.s_[b[0]:b[1], b[2]:b[3]]          # light is only needed where the element is
        cast = {k: shadow(l, e["z"], c, b) for k, l in self.used(e).items()}
        for k, l in self.used(e).items():
            s = cast[k]; out[k] = none.copy(); out[k][part] = lit(l, e["z"], z[part], n[part], self.dial("falloff"), e.get("through", 0), (b[0], b[2])) * (1 - self.dial("shadow_strength") * (none if s is None else s)[part])
        s = [cast[k] for k, l in self.used(e).items() if l.get("shadows", True)] + [contact(e["z"], c)]; s = [t for t in s if t is not None]
        return out, np.max(s, 0) if s else none

    def strength(self, l): return l["strength"] * (self.dial(l["dial"]) if l.get("dial") else 1)

    def source(self):
        """The light source itself: (core and rays, behind the heroes; spill, over everything)."""
        k = next(iter(self.lights)); l = self.lights[k]; z = np.zeros((self.H // S, self.W // S), "f4"); cl, bl = z.copy(), z.copy()
        for e in self.el:
            if e["z"] <= 0 and e.get("form") == "flat": continue
            a = self.alpha(e); g = cv2.cvtColor(self.rgba(e)[..., :3], cv2.COLOR_RGB2GRAY).astype("f4") / 255
            if e.get("group") == "clouds": cl = np.maximum(cl, a * (1 - .7 * g))
            else: bl = np.maximum(bl, a)
        core, wide = glow(l, *z.shape); r = rays(l, cl, bl); b = self.dial("light_source_brightness"); return np.clip(core * 1.2 + r * .6, 0, 1.4) * b, wide * b

    def grey(self, albedo=.42):
        H, W = self.H // S, self.W // S; im = np.zeros((H, W, 3), "f4"); core, wide = self.source(); col = np.array(next(iter(self.lights.values()))["colour"], "f4"); put = False
        lz = next(iter(self.lights.values()))["z"]
        for e in self.el:
            if not put and e["z"] > lz: im += core[..., None] * col; put = True
            m, s = self.maps(e); amb = .09 * (1 - self.dial("shadow_strength") * s); c = np.dstack([amb * .8, amb * .9, amb * 1.1])
            for k, v in m.items(): c = c + v[..., None] * self.strength(self.lights[k]) * np.array(self.lights[k]["colour"], "f4")
            a = self.alpha(e)[..., None]; im = im * (1 - a) + c * albedo * a
        if not put: im += core[..., None] * col
        im = im + wide[..., None] * col * .5; im = 1 - np.exp(-im * 1.35); return (np.clip(im, 0, 1) ** (1 / 2.2) * 255).round().astype("u1")


def save(path, a, size):
    m = (cv2.resize(np.clip(a, 0, 1).astype("f4"), size, interpolation=cv2.INTER_CUBIC).clip(0, 1) * 255).round().astype("u1"); os.makedirs(os.path.dirname(path), exist_ok=True)
    cv2.imwrite(path, np.dstack([np.full_like(m, 255)] * 3 + [m]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project"); ap.add_argument("do", choices=["check", "grey", "maps"]); ap.add_argument("rest", nargs="*"); v = ap.parse_args(); s = Scene(v.project)
    if v.do == "check":
        for e in s.el:
            for k, l in s.used(e).items(): print(f'{e["name"]:14} z {e["z"]:5}  {k}: {"from in front" if l["z"] > e["z"] else "from behind, rims only"}')
        if any(a["z"] > b["z"] for a, b in zip(s.el, s.el[1:])): sys.exit("elements must be listed from back to front")
    elif v.do == "grey":
        if any(e.get("place") for e in s.el): import comp; s = comp.Comp(v.project).s                # cutouts that comp.py puts in place first
        cv2.imwrite(v.rest[0], s.grey()[..., ::-1]); print("look at", v.rest[0])
    else:
        for e in s.el:
            if v.rest and e["name"] not in v.rest: continue
            m, sh = s.maps(e); a = s.alpha(e)
            for k, q in {**m, "shadow": sh}.items(): save(os.path.join(v.project, "maps", f'{e["name"]}_{k}.png'), q * a, (s.W, s.H))
            print(e["name"], ", ".join(m))
        c, w = s.source(); save(os.path.join(v.project, "maps", "source_core.png"), c, (s.W, s.H)); save(os.path.join(v.project, "maps", "source_spill.png"), w, (s.W, s.H))
