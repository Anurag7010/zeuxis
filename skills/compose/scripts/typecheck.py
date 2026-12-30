"""Check the lettering by the ink it really puts down, on the finished picture.

  python typecheck.py PROJECT RENDER.png [--type FILE.json] [--sheet OUT.png]      exit 1 if anything is found

Reads the "type" list of scene.json (or FILE.json). Words are compared with the "Words" part of brief.md. It reports
  crowded    ink of one line nearly touches another line: accents count, line heights do not
  edge       closer to the edge of the poster than 4% of its width
  contrast   letters against what is right around them: under 4.5:1 for small text, 3:1 for large
  busy       detail about as wide as the strokes behind the letters
  spacing    a gap between two letters that is much wider or tighter than the rest of the line
  covered    a letter with so much in front of it that it may be misread (a little crossing is good)
  spelling   words that are not in the brief exactly so, accents included
"""
import argparse, json, os, re, sys, unicodedata
import cv2
import numpy as np
from comp import font, letters
from measure import read
from plan import load


def glyphs(p, t, W, H):
    """One mask per letter, where it stands in the line."""
    n = len(t["text"])
    f = font(p, t)
    tr = t.get("track", 0) / 1000 * t["size"]; tot = f.getlength(t["text"]) + tr * (n - 1); x0 = t["at"][0] - {"center": tot / 2, "left": 0, "right": tot}[t.get("align", "center")]; out = []
    for k, c in enumerate(t["text"]):
        x = x0 + f.getlength(t["text"][:k + 1]) - f.getlength(c) + tr * k; m = f.getmask(c); b = f.getbbox(c, anchor="ls")
        if c.strip() and m.size[0]: out.append((c, round(x + b[0]), round(t["at"][1] + b[1]), np.asarray(m, "u1").reshape(m.size[::-1])))
        else: out.append((c, None, None, None))
    return out


def lum(rgb): v = np.asarray(rgb, "f4") / 255; v = np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4); return v @ np.float32([.2126, .7152, .0722])


def check(p, types, im, words=None, front=None):
    """front: for hidden type (opacity 0, a picture of the lettering lies over it), how much of each pixel the things before it cover."""
    H, W = im.shape[:2]; found = []; masks = [letters(p, t, W, H) > 100 for t in types]; say = lambda k, t, at, sev, what: found.append(dict(kind=k, line=t["text"], at=[int(v) for v in at], severity=sev, what=what)); box = []
    for m in masks: y, x = np.nonzero(m); box.append((x.min(), y.min(), x.max(), y.max()))
    for i, t in enumerate(types):
        x0, y0, x1, y1 = box[i]; m = min(x0, W - 1 - x1, y0, H - 1 - y1)
        if m < .04 * W: say("edge", t, [x0 if x0 < W - x1 else x1, y0], "medium", f"{m} px from the edge; keep {round(.04 * W)}")
        for j in range(len(types)):
            if j <= i or t.get("word") and t.get("word") == types[j].get("word"): continue          # pieces of one word stand close on purpose
            up, lo = (i, j) if box[i][1] < box[j][1] else (j, i)
            a, b = masks[up], masks[lo]; near = cv2.distanceTransform((~a).astype("u1"), cv2.DIST_L2, 5); d = np.where(b, near, 1e9); k = np.unravel_index(d.argmin(), d.shape)
            caps = [q["size"] * .7 for q in (types[up], types[lo])]; need = .55 * min(caps)          # half the height of the smaller capitals
            if d[k] < need: say("crowded", types[lo], [k[1], k[0]], "high" if d[k] < need / 2 else "medium", f'its ink comes within {d[k]:.0f} px of "{types[up]["text"]}"; at least {need:.0f} px is needed')
        cap = t["size"] * .7; small = cap < .03 * H; c = [int(t.get("color", "#f3e6c8")[k:k + 2], 16) for k in (1, 3, 5)]; Lt = float(lum(c)); r = max(3, int(cap * .12)); need = 4.5 if small else 3
        every = np.any(masks, 0); solid = cv2.dilate(every.astype("u1"), np.ones((5, 5))); gl = glyphs(p, t, W, H); low, busy, hid = [], [], []
        for c_, gx, gy, g in gl:
            if g is None: continue
            h, w = g.shape; X0, Y0, X1, Y1 = max(gx - r, 0), max(gy - r, 0), min(gx + w + r, W), min(gy + h + r, H); z = np.zeros((Y1 - Y0, X1 - X0), "u1"); sy, sx = max(gy, 0) - Y0, max(gx, 0) - X0; gg = g[:z.shape[0] - sy, :z.shape[1] - sx]; z[sy:sy + gg.shape[0], sx:sx + gg.shape[1]] = gg > 100
            ring = (cv2.dilate(z, np.ones((2 * r + 1,) * 2)) > 0) & (solid[Y0:Y1, X0:X1] == 0); q = im[Y0:Y1, X0:X1, 2::-1][ring]
            ink = np.zeros(z.shape, bool); ink[sy:sy + gg.shape[0], sx:sx + gg.shape[1]] = gg > 235; D = np.abs(im[Y0:Y1, X0:X1, 2::-1][ink].astype("f4") - np.float32(c)).max(1); gone = 0 if ink.sum() <= 30 else float((D > 60).mean()) if t.get("opacity", 1) or not front or i not in front else float((front[i][Y0:Y1, X0:X1][ink] > .35).mean())          # strokes thinner than a pixel never have the full colour
            if gone > .3: hid.append((gone, c_, gx + w // 2, gy + h // 2)); continue
            if len(q) < 30: continue
            v = np.sort((np.maximum(lum(q), Lt) + .05) / (np.minimum(lum(q), Lt) + .05)); low.append((float(v[len(v) // 5]), c_, gx + w // 2, gy + h // 2))
            L = cv2.cvtColor(im[Y0:Y1, X0:X1, :3].astype("f4") / 255, cv2.COLOR_BGR2LAB)[..., 0]; w_ = ring.astype("f4"); s = max(1.5, cap * .05); B = lambda a, k: cv2.GaussianBlur(a, (0, 0), k); fine = B(L * w_, s * .4) / (B(w_, s * .4) + 1e-3) - B(L * w_, s * 2.5) / (B(w_, s * 2.5) + 1e-3); busy.append((float(fine[ring].std()), c_, gx + w // 2, gy + h // 2))
        if hid: v = max(hid); say("covered", t, v[2:], "high" if v[0] > .5 or len(hid) > 1 else "medium", ", ".join(f'"{h[1]}" {h[0]:.0%} covered' for h in hid) + "; under 30% keeps the word readable")
        if low and min(low)[0] < need: v = min(low); say("contrast", t, v[2:], "high" if v[0] < need * .7 else "medium", f'{v[0]:.1f}:1 around "{v[1]}"; {need}:1 is needed ({sum(a[0] < need for a in low)} of {len(low)} letters)')
        if busy and np.mean([b[0] > BUSY for b in busy]) > .25: v = max(busy); say("busy", t, v[2:], "medium", f"detail as fine as the strokes behind {sum(b[0] > BUSY for b in busy)} of {len(busy)} letters (worst {v[0]:.1f} L*, limit {BUSY}); calm it, or put cloud or shade behind")
        gaps = []
        for a, b in zip(gl, gl[1:]):
            if a[3] is None or b[3] is None: continue
            rows = range(max(a[2], b[2]), min(a[2] + a[3].shape[0], b[2] + b[3].shape[0])); g = [min((b[1] + int(np.argmax(rb))) - (a[1] + a[3].shape[1] - 1 - int(np.argmax(ra[::-1]))), .45 * cap) for y in rows if (ra := a[3][y - a[2]] > 100).any() and (rb := b[3][y - b[2]] > 100).any()]
            if len(g) > 3: gaps.append((float(np.mean(g)) / cap, a[0] + b[0], (a[1] + a[3].shape[1] + b[1]) // 2, a[2]))
        if len(gaps) > 3 and not small:
            med = np.median([g[0] for g in gaps])
            for g in gaps:
                if abs(g[0] - med) > .16: say("spacing", t, g[2:], "medium", f'"{g[1]}" is {"wide" if g[0] > med else "tight"}: {g[0] * cap:.0f} px against {med * cap:.0f} px in the rest; kern it by hand')
        if words is not None:
            n = lambda s: unicodedata.normalize("NFC", s).casefold()
            if n(t["text"]) not in n(t.get("word", t["text"])) or not any(f" {n(t.get('word', t['text']))} " in f" {n(w)} " for w in words): say("spelling", t, [x0, y0], "high", "not in the brief like this; the brief has: " + "; ".join(words))
    return found


BUSY = 5.0


def brief_words(p):
    f = os.path.join(p, "brief.md")
    if not os.path.exists(f): return None
    m = re.search(r"Words[^\n:]*:(.*?)(?=\n[A-Z][^\n]*:|\Z)", open(f).read(), re.S); w = [x.strip(" -*\"") for x in re.split(r"[\n;]", m.group(1)) if x.strip(" -*\"")] if m else []
    return w or None


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("project"); ap.add_argument("render"); ap.add_argument("--type"); ap.add_argument("--sheet"); v = ap.parse_args()
    q = json.load(open(v.type)) if v.type else load(v.project, "scene.json"); im = read(v.render); W, H = q["canvas"]
    if im.shape[1] != W: im = cv2.resize(im, (W, H), interpolation=cv2.INTER_CUBIC)
    front = None
    if any(t.get("opacity") == 0 for t in q["type"]):
        import comp
        els = [(e["z"], comp.cv2.imread(e["file"] if os.path.isabs(e["file"]) else os.path.join(v.project, e["file"]), -1)[..., 3].astype("f4") / 255 * e.get("opacity", 1)) for e in comp.Comp(v.project).s.el if e.get("group") in ("clouds", "figures", "heroes", "frame")]
        front = {i: np.max([a for z, a in els if z > t["z"]] or [np.zeros((H, W), "f4")], 0) for i, t in enumerate(q["type"]) if t.get("opacity") == 0}
    r = check(v.project, q["type"], im, q.get("words") or brief_words(v.project), front)
    for f in r: print(f'{f["severity"]:7}{f["kind"]:9}"{f["line"]}" at {f["at"]}: {f["what"]}')
    if v.sheet:
        for f in r: cv2.circle(im, f["at"], 60, (0, 0, 255), 6); cv2.putText(im, f["kind"], (f["at"][0] + 66, f["at"][1]), 0, 1.6, (0, 0, 255), 4)
        cv2.imwrite(v.sheet, im)
    print(f"{len(r)} found" if r else "lettering is clean"); sys.exit(bool(r))
