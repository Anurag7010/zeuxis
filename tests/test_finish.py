"""Both checks pass on one coherent picture and fail, naming the right element, when it is spoiled."""
import os, sys
import cv2, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../skills/compose/scripts"))
import finish
H, W = 1000, 800


def scene():
    """A frame with real straight mouldings, a cloud and a hero, all from one 'camera'."""
    rng = np.random.default_rng(3); y, x = np.mgrid[0:H, 0:W].astype("f4"); T = lambda s, k: cv2.GaussianBlur(rng.standard_normal((H, W)).astype("f4"), (0, 0), s) * s * k
    f = np.full((H, W), 95, "f4"); f[:, 60:66] += 45; f[:, 120:124] -= 40; f[80:86] += 45; f = cv2.GaussianBlur(f, (0, 0), 2) + T(2, 18);          # a lens never draws a perfectly hard edge
    fa = np.where((x < 160) | (x > W - 160) | (y < 160), 255, 0)
    c = 150 + T(25, 60) + T(2, 18); ca = np.clip((y - 700 - T(30, 90)) * 4, 0, 255); h = 125 + T(12, 40) + T(2, 26); ha = np.clip((1 - np.hypot((x - 400) / 170, (y - 520) / 260)) * 900, 0, 255)
    return [("frame", "frame", f, fa), ("hero", "heroes", h, ha), ("cloud", "clouds", c, ca)]


def render(els, spoil=lambda n, v: v, after=lambda i: i):
    im = np.full((H, W), 60, "f4")
    for n, g, v, a in els: v = spoil(n, v); im = im * (1 - a / 255) + v * a / 255
    im = after(im) + np.random.default_rng(9).standard_normal((H, W)) * 2.5; return np.repeat(im.clip(0, 255).astype("u1")[..., None], 3, 2)


def run(**k):
    e = scene(); rgba = [(n, g, np.dstack([v] * 3 + [a]).clip(0, 255).astype("u1")) for n, g, v, a in e]; return {(q["kind"], q["element"]) for q in finish.check(".", render(e, **k), rgba)[0]}


def test_clean(): assert run() == set()                       # the frame's own straight mouldings are not seams


def test_a_mask_edge_is_a_seam():
    def slab(i): i[720:950, 300:520] += 22; return i
    assert ("seam", "cloud") in run(after=slab)


def test_one_element_too_sharp():
    assert ("sharpness", "frame") in run(spoil=lambda n, v: v + 3.2 * (v - cv2.GaussianBlur(v, (0, 0), 2)) if n == "frame" else v)


def test_two_subjects_that_do_not_match():
    e = scene(); n, g, v, a = e[1]; half = lambda s: np.where((np.arange(W) < 400) == s, a, 0); e[1:2] = [("left", "heroes", v, half(True)), ("right", "heroes", cv2.GaussianBlur(v, (0, 0), 2.2), half(False))]
    rgba = [(n, g, np.dstack([v] * 3 + [a]).clip(0, 255).astype("u1")) for n, g, v, a in e]; assert ("sharpness", "right") in {(q["kind"], q["element"]) for q in finish.check(".", render(e), rgba)[0]}


def test_one_element_too_noisy():
    assert ("grain", "cloud") in run(spoil=lambda n, v: v + np.random.default_rng(5).standard_normal(v.shape) * 14 if n == "cloud" else v)


def test_too_clean_counts_in_the_light_but_not_in_near_black():
    """The shared grain itself fades to a tenth there: three dark clouds of El Clásico v3 were called clean and were not."""
    def run_at(level):
        e = scene(); rng = np.random.default_rng(9); im = np.full((H, W), 60, "f4"); els = []
        for n, g, v, a in e:
            if n == "cloud": v = np.full((H, W), level, "f4")
            im = im * (1 - a / 255) + v * a / 255; els.append((n, g, np.dstack([v] * 3 + [a]).clip(0, 255).astype("u1")))
        ca = e[2][3] / 255; im = im + rng.standard_normal((H, W)) * np.where(ca > .5, .25, 2.5); return {(q["kind"], q["element"]) for q in finish.check(".", np.repeat(im.clip(0, 255).astype("u1")[..., None], 3, 2), els)[0]}
    assert ("grain", "cloud") in run_at(150) and ("grain", "cloud") not in run_at(10)


def test_loose_bits_beside_a_figure():
    a = np.zeros((400, 400), "u1"); cv2.circle(a, (200, 200), 90, 255, -1); assert not finish.crumbs("angel", a)
    for x in (40, 60, 80): cv2.circle(a, (x, 60), 4, 255, -1)
    assert finish.crumbs("angel", a)[0]["kind"] == "crumbs"


def test_rain_tiles_have_no_edges(tmp_path):
    import cv2, effects, numpy as np
    cv2.imwrite(str(tmp_path / "r.png"), np.full((300, 400, 4), 255, "u1")); a = effects.sheet([str(tmp_path / "r.png")], (900, 900), 1, 9)[..., 3].astype("f4")
    assert max(np.abs(np.diff(a, axis=0)).max(), np.abs(np.diff(a, axis=1)).max()) < 12          # a hard tile edge jumps by 255
