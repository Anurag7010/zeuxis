"""Make every element look as if one camera took it, and check it.

  python finish.py PROJECT check RENDER.png       seams and sharpness, element by element, each with its fix; exit 1 if any
  python finish.py PROJECT match                  write "soft" into scene.json for elements sharper than the main subject

The finish itself (fine grain, a little paper, glow round the highlights) is the last group of layers from comp.py.
One dial, "finish", moves all of it together; 0 is off. shortcut: no colour fringing, it cannot be a layer; if you want
it, use Lens Correction on a flattened copy.

seam       a straight line on an element that is not in its photo: a cut mask, a cut light map, a patch. A straight outline is a
           seam only on cloud and smoke; for figures inspect_cut.py looks at the outline
sharpness  fine detail of each element at its final size against the main subject. Near and far things may be softer.
crumbs     loose bits beside a figure
grain      noise in the flat parts of each element against the whole picture
"""
import argparse, os, sys
import cv2
import numpy as np
from measure import read
from plan import load, store


def layers(size, d, seed=7):
    """(name, picture, blend) for the shared finish at strength d. Grey means no change in Overlay and Soft Light."""
    h, w = size; rng = np.random.default_rng(seed); n = lambda s: cv2.GaussianBlur(rng.standard_normal((h, w)).astype("f4"), (0, 0), s); z = lambda a: a / (a.std() + 1e-6)
    grain = z(z(n(.6)) + .5 * z(n(1.3))) * .055 * d; paper = z(z(n(2)) + z(n(9)) + .6 * z(cv2.GaussianBlur(rng.standard_normal((h, w)).astype("f4"), (0, 0), sigmaX=14, sigmaY=.8))) * .018 * d
    g = lambda a: np.repeat(np.clip(.5 + a, 0, 1)[..., None], 3, 2); return [("Paper", g(paper), "Soft Light"), ("Grain", g(grain), "Overlay")]


def halation(im, d):
    """Highlights bleed a little warm light, as in film. From the picture itself; added as Screen."""
    v = np.clip((im - .78) / .22, 0, 1).max(2, keepdims=True) * im; s = im.shape[1] / 1200
    return np.clip(cv2.GaussianBlur(v, (0, 0), 9 * s) * np.float32([1, .72, .5]) * .16 * d + cv2.GaussianBlur(v, (0, 0), 30 * s) * np.float32([1, .8, .6]) * .10 * d, 0, 1)


def detail(L, m, s=1.0):
    """Edge energy between one and three pixels over the surface m, with noise taken out."""
    k = m.astype("f4"); B = lambda a, q: cv2.GaussianBlur(a * k, (0, 0), q) / (cv2.GaussianBlur(k, (0, 0), q) + 1e-3); b = B(L, .8 * s) - B(L, 2.4 * s); v = np.abs(b[m]); return float(np.percentile(v, 95)) if v.size > 500 else None


def noise(L, m):
    """Pixel noise in the flattest quarter of the surface: a robust reading of the high-pass residue."""
    r = cv2.filter2D(L, -1, np.float32([[1, -2, 1], [-2, 4, -2], [1, -2, 1]]) / 6); g = cv2.GaussianBlur(cv2.Laplacian(cv2.GaussianBlur(L, (0, 0), 3), cv2.CV_32F) ** 2, (0, 0), 6); q = m & (g <= np.percentile(g[m], 30)); return float(np.median(np.abs(r[q])) * 1.4826) if q.sum() > 300 else None


def lines(L, m, short):
    """Long straight edges, as (x0, y0, x1, y1), strongest first."""
    e = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD).detect((cv2.GaussianBlur(L, (0, 0), 1).clip(0, 100) * 2.55).astype("u1"))[0]
    if e is None: return []
    e = e.reshape(-1, 4); n = np.hypot(e[:, 2] - e[:, 0], e[:, 3] - e[:, 1]); e = e[n > short]; mid = ((e[:, :2] + e[:, 2:]) / 2).astype(int); H, W = m.shape
    return [tuple(map(float, q)) for q, c in zip(e, mid) if m[min(max(c[1], 0), H - 1), min(max(c[0], 0), W - 1)]]


def same(a, b, near=7):
    """Is line a a stretch of line b?"""
    p, q = np.float32(b[:2]), np.float32(b[2:]); d = q - p; L = np.linalg.norm(d); d = d / L; n = np.float32([-d[1], d[0]]); ends = [np.float32(a[:2]), np.float32(a[2:])]
    return all(abs((e - p) @ n) < near for e in ends) and max((e - p) @ d for e in ends) > -near and min((e - p) @ d for e in ends) < L + near


def check(project, im, elements=None):
    """im: BGR render, any size. elements: [(name, group, RGBA as placed)] back to front; from the project if left out."""
    ink = None
    if elements is None:
        import comp
        c = comp.Comp(project); t = [comp.letters(c.p, q, c.s.W, c.s.H) for q in c.q.get("type", [])]; ink = cv2.dilate(np.max(t, 0), np.ones((15, 15))) > 0 if t else None; elements = [(e["name"], e.get("group"), (cv2.cvtColor(cv2.imread(os.path.join(c.p, os.path.expanduser(e["file"])), -1), cv2.COLOR_BGRA2RGBA) * np.float32([1, 1, 1, e.get("opacity", 1)])).astype("u1")) for e in c.s.el]
    H, W = elements[0][2].shape[:2]
    if im.shape[1] != W: im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA if im.shape[1] > W else cv2.INTER_CUBIC)
    lab = lambda a: cv2.cvtColor(a.astype("f4") / 255, cv2.COLOR_BGR2LAB)[..., 0]; L = lab(im[..., :3]); found, row = [], {}; above = np.zeros((H, W), "u1"); vis = {}; short = .055 * W
    for n, g, r in reversed(elements): a = r[..., 3]; vis[n] = (a > 235) & (above < 12); above = np.maximum(above, a)
    rim = {n: cv2.dilate(cv2.morphologyEx((r[..., 3] > 127).astype("u1"), cv2.MORPH_GRADIENT, np.ones((3, 3))), np.ones((11, 11))) > 0 for n, g, r in elements}; order = [n for n, _, _ in elements]
    for n, g, r in elements:
        if g in ("figures", "heroes"): found += crumbs(n, r[..., 3])
        others = np.any([rim[o] for o in order if o != n] or [np.zeros((H, W), bool)], 0) | (ink if ink is not None else False)      # edges that belong to something else, or to a letter
        if ink is not None: vis[n] &= ~ink
        m = cv2.erode(vis[n].astype("u1"), np.ones((9, 9))) > 0
        if m.sum() < .004 * H * W or g == "effects": continue
        src = lab(r[..., 2::-1]); d = detail(L, m); s = detail(src, m); lv = np.median(L[m]); k = (np.percentile(L[m], 90) - np.percentile(L[m], 10) + 4); row[n] = dict(group=g, detail=d / k, noise=noise(L, m), light=lv, at=[int(v[len(v) // 2]) for v in np.nonzero(m)[::-1]])
        near = cv2.dilate(vis[n].astype("u1"), np.ones((13, 13))) > 0; near[:12] = near[-12:] = 0; near[:, :12] = near[:, -12:] = 0; base = lines(src, near, short * .45)      # the element's own photo, straight lines and all
        for q in lines(L, near, short):
            if any(same(q, b) for b in base): continue
            x0, y0, x1, y1 = q; t = np.linspace(.1, .9, 15); px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t; nx, ny = np.float32([-(y1 - y0), x1 - x0]) / np.hypot(x1 - x0, y1 - y0) * 6; G = lambda sgn: L[np.clip(py + sgn * ny, 0, H - 1).astype(int), np.clip(px + sgn * nx, 0, W - 1).astype(int)]; step = G(1) - G(-1)
            I = np.clip(py, 0, H - 1).astype(int), np.clip(px, 0, W - 1).astype(int)
            if others[I].mean() > .4 or rim[n][I].mean() > .4 and g not in ("clouds", "effects"): continue      # a frame or a figure may have a straight outline; a cloud may not
            if abs(np.median(step)) < 3 or np.mean(np.sign(step) == np.sign(np.median(step))) < .85: continue                              # neither visible nor continuous
            found.append(dict(kind="seam", element=n, at=[int(x0), int(y0), int(x1), int(y1)], what=f"a straight edge {np.hypot(x1 - x0, y1 - y0):.0f} px long that its photo does not have; soften the mask or the light map there"))
    main = [q for q in row.values() if q["group"] == "heroes"] or sorted(row.values(), key=lambda q: -q["detail"])[1:2] or list(row.values()); D = np.median([q["detail"] for q in main]); top = max(q["detail"] for q in main); N = np.median([q["noise"] for q in row.values() if q["noise"] is not None])
    for n, q in row.items():
        if q["group"] != "heroes" and q["detail"] > 1.8 * D: found.append(dict(kind="sharpness", element=n, at=q["at"], what=f'{q["detail"] / D:.1f} times as sharp as the main subject; set "soft": {soft(q["detail"] / D)} on it'))
        if q["group"] == "heroes" and q["detail"] < top / 1.8: found.append(dict(kind="sharpness", element=n, at=q["at"], what=f'{top / q["detail"]:.1f} times softer than the other main subject; soften the other one, never sharpen this one'))
        if q["noise"] is not None and max(q["noise"], .12) > 2.2 * max(N, .12): found.append(dict(kind="grain", element=n, at=q["at"], what=f'{q["noise"] / max(N, .12):.1f} times as noisy as the picture; blur it slightly before the shared grain'))
        elif q["noise"] is not None and N > .25 and q["noise"] < N * min(1, q["light"] / 38) / 2.6:          # the shared grain fades with the light: at L* 3 a tenth of it is left
             found.append(dict(kind="grain", element=n, at=q["at"], what="cleaner than everything round it; it is missing the shared grain"))
    return found, row


def crumbs(n, a):
    """Loose bits a cutout left behind. Over a busy ground nobody sees them; over open sky they are dirt."""
    k, _, st, c = cv2.connectedComponentsWithStats((a > 40).astype("u1")); big = st[1:, 4].max(initial=0); bits = [i for i in range(1, k) if 20 < st[i, 4] < .01 * big]
    if len(bits) < 3: return []
    i = max(bits, key=lambda i: st[i, 4]); return [dict(kind="crumbs", element=n, at=[int(v) for v in c[i]], what=f"{len(bits)} loose bits beside the cutout; clean its mask")]


def soft(ratio): return round(float(min(.55 * np.sqrt(max(ratio / 1.3, 1) - 1) + .5, 3)), 1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("project"); ap.add_argument("do", choices=["check", "match"]); ap.add_argument("render", nargs="?"); v = ap.parse_args()
    f = v.render or os.path.join(v.project, "out/preview.png"); r, row = check(v.project, read(f))
    for n, q in row.items(): print(f'{n:12} detail {q["detail"]:.3f}  noise {q["noise"] if q["noise"] is None else round(q["noise"], 2)}')
    if v.do == "check":
        for q in r: print(f'{q["kind"]:10}{q["element"]:12}at {q["at"]}: {q["what"]}')
        print(f"{len(r)} found" if r else "one picture"); sys.exit(bool(r))
    s = load(v.project, "scene.json"); D = np.median([q["detail"] for q in row.values() if q["group"] == "heroes"] or [q["detail"] for q in row.values()])
    for e in s["elements"]:
        q = row.get(e["name"])
        if q and e.get("group") != "heroes" and q["detail"] > 1.8 * D: e["soft"] = max(e.get("soft", 0), soft(q["detail"] / D)); print(e["name"], "soft", e["soft"], "" if e.get("place") else "(give it a place for this to work)")
    store(v.project, "scene.json", s)
