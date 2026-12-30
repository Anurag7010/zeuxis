"""Compare a cutout with the photo it came from, before it goes anywhere near the poster.

  python inspect_cut.py PHOTO CUT.png OUT_DIR [--at x,y] [--path P.json] [--behind poster_crop.png]
         [--missing "answer"] [--reads-as "answer"]

CUT is photo-sized, or a crop whose top left corner is at --at. Writes sheet.png (photo with the outline, then the cut
on black, white, magenta and the real background) and report.json. It looks for
  missing    the outline runs through the subject: the same surface goes on outside it
  kept       old background inside the outline
  crumbs     pieces attached to nothing
  straight   ruler-straight outline where the photo has no such edge: a coarse polygon used as the final edge
  gaps       small holes. The mask may be right, but put a calm mid-tone behind them.
Findings are places to look, not verdicts, and it works by colour alone. A lost part in the background's own colour (a
grey wing on a grey sky, curls trimmed to a cap) is NOT found, and a kept one may be called background: compare the cut
with the photo yourself. Then two questions must be answered in writing, or the exit code stays 1:
"Is anything missing that was in the photo?" and "Would someone who never saw the photo know what this is?"
"""
import argparse, json, os, sys
import cv2
import numpy as np
from trace import fill, load

LONG = 640


def regions(mask, floor):
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask.astype("u1"), connectivity=8)
    return [(lab == i, st[i]) for i in range(1, n) if st[i, 4] >= floor]


def outline(m):
    return [c[:, 0].astype("f8") for c in cv2.findContours(m.astype("u1"), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)[0] if len(c) > 30]


def contrast_across(lab, m, reach):
    """For each outline point: colour difference between just inside and just outside. Low means no edge there."""
    d = cv2.distanceTransform(m.astype("u1"), cv2.DIST_L2, 5) - cv2.distanceTransform(1 - m.astype("u1"), cv2.DIST_L2, 5)
    d = cv2.GaussianBlur(d, (0, 0), 2); gx, gy = cv2.Sobel(d, cv2.CV_32F, 1, 0), cv2.Sobel(d, cv2.CV_32F, 0, 1); n = np.hypot(gx, gy) + 1e-6
    s = cv2.GaussianBlur(lab, (0, 0), 1.2); H, W = m.shape
    e = cv2.morphologyEx(m.astype("u1"), cv2.MORPH_GRADIENT, np.ones((2, 2), "u1")) > 0; ys, xs = np.where(e)
    ux, uy = gx[ys, xs] / n[ys, xs], gy[ys, xs] / n[ys, xs]
    at = lambda k: s[np.clip((ys + uy * k).round().astype(int), 0, H - 1), np.clip((xs + ux * k).round().astype(int), 0, W - 1)]
    out = np.zeros(m.shape, "f4"); out[ys, xs] = np.linalg.norm(at(reach) - at(-reach), axis=1); return e, out


def straight_runs(m, lab, floor):
    """Outline stretches that stay within half a pixel of a line although the photo shows no edge along them."""
    L = cv2.GaussianBlur(lab, (0, 0), 1); g = np.max([np.hypot(cv2.Sobel(L[..., i], cv2.CV_32F, 1, 0), cv2.Sobel(L[..., i], cv2.CV_32F, 0, 1)) for i in range(3)], 0)
    edge = cv2.dilate(g, np.ones((3, 3))) > max(14, 1.5 * np.median(g)); H, W = m.shape; out = []
    for c in outline(m):
        i, n = 0, len(c)
        while i + floor < n:
            j = i + floor
            def off(j):
                a, b = c[i], c[j]; d = b - a; L_ = np.linalg.norm(d)
                return 9 if L_ < .8 * (j - i) * .7 else np.abs(d[0] * (c[i:j, 1] - a[1]) - d[1] * (c[i:j, 0] - a[0])).max() / L_
            if off(j) > .75: i += 3; continue
            while j + 3 < n and off(j + 3) <= .75: j += 3
            p = c[i:j].astype(int); border = ((p <= 1) | (p >= [W - 2, H - 2])).any(1).mean()
            if border < .3 and edge[p[:, 1], p[:, 0]].mean() < .5: out.append((p[0].tolist(), p[-1].tolist()))
            i = j
    return out


def inspect(photo, alpha, path=None):
    """photo BGR and alpha (0 to 1) of the same size. Returns findings in photo pixels, and an overlay for the sheet."""
    ys, xs = np.where(alpha > .3); size = max(np.ptp(ys), np.ptp(xs)); g = int(size * .22)
    y0, y1, x0, x1 = max(ys.min() - g, 0), min(ys.max() + g, alpha.shape[0]), max(xs.min() - g, 0), min(xs.max() + g, alpha.shape[1])
    s = min(1, LONG / max(y1 - y0, x1 - x0)); R = lambda a: cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    im, a = R(photo[y0:y1, x0:x1]), R(alpha[y0:y1, x0:x1].astype("f4")); m = a > .5; k = size * s
    hide = np.zeros(m.shape, bool)
    for q in (path or {}).get("hidden", []): hide |= R(fill(alpha.shape, [q])[y0:y1, x0:x1]) > .1
    near_hidden = cv2.dilate(hide.astype("u1"), np.ones((9, 9), "u1")) > 0
    el = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(r) + 1,) * 2)
    lab = cv2.cvtColor(im.astype("f4") / 255, cv2.COLOR_BGR2LAB)
    # a second opinion from colour alone: the core of the cut against what lies well outside it
    G = np.where(m, cv2.GC_PR_FGD, cv2.GC_PR_BGD).astype("u1"); G[cv2.erode(m.astype("u1"), el(k * .045), borderValue=0) > 0] = cv2.GC_FGD
    G[(cv2.dilate(m.astype("u1"), el(k * .13)) == 0) | hide] = cv2.GC_BGD
    cv2.setRNGSeed(1); cv2.grabCut(im, G, None, np.zeros((1, 65)), np.zeros((1, 65)), 4, cv2.GC_INIT_WITH_MASK)
    fg = cv2.morphologyEx(((G == 1) | (G == 3)).astype("u1"), cv2.MORPH_OPEN, np.ones((3, 3), "u1")) > 0
    e, c = contrast_across(lab, m, max(2.5, k * .008)); soft = e & (c < 11)
    P = lambda st: [int(x0 + (st[0] + st[2] / 2) / s), int(y0 + (st[1] + st[3] / 2) / s)]
    F, over = [], np.zeros(m.shape + (3,), "f4")
    def add(kind, r, st, note):
        F.append({"kind": kind, "at": P(st), "size": int(max(st[2], st[3]) / s), "note": note}); over[r] = {"missing": (60, 60, 255), "kept": (255, 120, 40), "gaps": (255, 0, 255)}[kind]
    grown = lambda r, n=2: cv2.dilate(r.astype("u1"), np.ones((2 * n + 1,) * 2, "u1")) > 0
    for kind, zone in (("missing", fg & ~cv2.dilate(m.astype("u1"), np.ones((3, 3), "u1")).astype(bool) & ~near_hidden), ("kept", ~fg & cv2.erode(m.astype("u1"), np.ones((3, 3), "u1"), borderValue=1).astype(bool))):
        for r, st in regions(zone, k * k * .0011):
            line = grown(r, 3) & e; through = line & soft                          # does the outline cross one surface here?
            if line.sum() and through.sum() >= max(6, .3 * line.sum()) and st[4] / (max(st[2], st[3]) + 1) > k * .008:
                add(kind, r, st, "the same surface goes on outside the outline" if kind == "missing" else "looks like the old background")
    # crumbs are counted at full size: a few loose pixels vanish when the picture is made smaller
    n, lb, st, ct = cv2.connectedComponentsWithStats((alpha > .15).astype("u1"), connectivity=8); big = st[1:, 4].max()
    loose = [i for i in range(1, n) if 3 <= st[i, 4] < .02 * big and alpha[st[i, 1]:st[i, 1] + st[i, 3], st[i, 0]:st[i, 0] + st[i, 2]].max() > .3]
    if loose:
        w = max(loose, key=lambda i: st[i, 4]); F.append({"kind": "crumbs", "at": [int(v) for v in ct[w]], "size": int(max(st[w, 2:4])), "note": f"{len(loose)} loose pieces, {int(st[loose, 4].sum())} px in all; this is the largest"})
        for i in loose: cv2.circle(over, (int((ct[i][0] - x0) * s), int((ct[i][1] - y0) * s)), 4, (0, 255, 255), 1)
    for r, st in regions(~m, 4):
        if st[4] < k * k * .012 and st[0] > 0 and st[1] > 0 and st[0] + st[2] < m.shape[1] and st[1] + st[3] < m.shape[0]: add("gaps", r, st, "small hole: needs a calm mid-tone behind it")
    for p, q in straight_runs(m & ~hide, lab, max(16, int(k * .05))):
        mid = ((p[0] + q[0]) // 2, (p[1] + q[1]) // 2)
        if near_hidden[mid[1], mid[0]]: continue
        F.append({"kind": "straight", "at": [int(x0 + mid[0] / s), int(y0 + mid[1] / s)], "size": int(np.hypot(q[0] - p[0], q[1] - p[1]) / s), "note": "straight outline, no such edge in the photo"}); cv2.line(over, p, q, (0, 200, 0), 3)
    if hide.any(): ys, xs = np.where(hide); F.append({"kind": "hidden", "at": P([xs.min(), ys.min(), np.ptp(xs), np.ptp(ys)]), "size": int(np.ptp(xs) / s), "note": "covered by something else in the photo: cover the same part in the poster"})
    return F, (im, a, over, (x0, y0, s))


def sheet(view, F, cut, behind, out, h=620):
    im, a, over, (x0, y0, s) = view; A = a[..., None]
    fgc = cv2.resize(cut[y0:, x0:][:round(im.shape[0] / s), :round(im.shape[1] / s)], (im.shape[1], im.shape[0]), interpolation=cv2.INTER_AREA)
    src = im.copy(); mk = over.any(2); src[mk] = (src[mk] * .45 + over[mk] * .55).astype("u1")
    cv2.drawContours(src, cv2.findContours((a > .5).astype("u1"), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)[0], -1, (120, 255, 120), 1)
    for i, f in enumerate(F): cv2.putText(src, f'{i} {f["kind"]}', (int((f["at"][0] - x0) * s) + 4, int((f["at"][1] - y0) * s)), 0, .42, (0, 0, 0), 3, cv2.LINE_AA); cv2.putText(src, f'{i} {f["kind"]}', (int((f["at"][0] - x0) * s) + 4, int((f["at"][1] - y0) * s)), 0, .42, (255, 255, 255), 1, cv2.LINE_AA)
    on = lambda b: (fgc * A + np.array(b) * (1 - A)).clip(0, 255).astype("u1"); v = [im, src, on((0, 0, 0)), on((255, 255, 255)), on((255, 0, 255))]
    if behind is not None: v.append(on(cv2.resize(behind, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_AREA)))
    k = h / im.shape[0]; v = [cv2.resize(t, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC) for t in v]
    if len(v) % 2: v.append(np.full_like(v[0], 30))
    cv2.imwrite(out, np.vstack([np.hstack(v[:len(v) // 2]), np.hstack(v[len(v) // 2:])]))


def run(photo, cut, out, at=(0, 0), path=None, behind=None, missing=None, reads_as=None):
    full = np.zeros(photo.shape[:2] + (4,), "u1"); full[at[1]:at[1] + cut.shape[0], at[0]:at[0] + cut.shape[1]] = cut
    F, view = inspect(photo, full[..., 3].astype("f4") / 255, path); os.makedirs(out, exist_ok=True)
    sheet(view, F, full[..., :3], behind, os.path.join(out, "sheet.png"))
    d = {"findings": F, "questions": {"Is anything missing that was in the photo?": missing, "Would someone who never saw the photo know what this is?": reads_as}}
    json.dump(d, open(os.path.join(out, "report.json"), "w"), indent=1); return d


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for n in ("photo", "cut", "out"): ap.add_argument(n)
    ap.add_argument("--at", default="0,0"); ap.add_argument("--path"); ap.add_argument("--behind"); ap.add_argument("--missing"); ap.add_argument("--reads-as")
    v = ap.parse_args(); c = cv2.imread(v.cut, -1)
    if c is None or c.ndim < 3 or c.shape[2] != 4: raise SystemExit(f"{v.cut} is not a cutout with transparency")
    d = run(cv2.imread(v.photo), c, v.out, [int(x) for x in v.at.split(",")], load(v.path) if v.path else None, cv2.imread(v.behind) if v.behind else None, v.missing, v.reads_as)
    for i, f in enumerate(d["findings"]): print(f'{i:2} {f["kind"]:9}at {f["at"]}, {f["size"]} px: {f["note"]}')
    print("look at", os.path.join(v.out, "sheet.png"))
    open_q = [q for q, r in d["questions"].items() if not r or len(r.split()) < 4]
    for q in open_q: print("ANSWER IN WRITING:", q)
    sys.exit(bool(open_q))
