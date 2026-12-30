"""Cutting tools on small synthetic pictures, so they run without the matting model or version 1's files."""
import os, sys
import cv2, numpy as np, pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../skills/compose/scripts"))
import inspect_cut, matte, recolour, trace


@pytest.fixture(scope="module")
def scene():
    """An orange figure with an arm, on noisy blue. Returns the photo (BGR) and the true mask."""
    r = np.random.default_rng(1); m = np.zeros((500, 500), "u1")
    cv2.ellipse(m, (220, 260), (90, 150), 0, 0, 360, 255, -1, cv2.LINE_AA); cv2.ellipse(m, (350, 190), (90, 22), -20, 0, 360, 255, -1, cv2.LINE_AA)
    a = m[..., None] / 255.; im = np.array([40, 120, 220]) * a + np.array([150, 90, 50]) * (1 - a) + r.normal(0, 4, (500, 500, 3))
    return im.clip(0, 255).astype("u1"), m / np.float32(255)


kinds = lambda im, a, path=None: {f["kind"] for f in inspect_cut.inspect(im, a.astype("f4"), path)[0]}


def test_true_cut_is_clean(scene): assert not kinds(*scene)


def test_lost_arm_is_missing_unless_declared_hidden(scene):
    im, m = scene; cut = m.copy(); cut[:, 318:] = 0
    assert "missing" in kinds(im, cut)
    k = kinds(im, cut, {"hidden": [[[300, 120], [470, 120], [470, 260], [300, 260]]]}); assert "missing" not in k and "hidden" in k


def test_background_crumbs_and_polygon_edges_are_found(scene):
    im, m = scene
    fat = m.copy(); cv2.ellipse(fat, (120, 330), (60, 50), 0, 0, 360, 1, -1); assert "kept" in kinds(im, fat)
    dots = m.copy(); dots[60:63, 60:64] = 1; assert "crumbs" in kinds(im, dots)
    poly = np.zeros_like(m); cv2.fillPoly(poly, [np.array([[100, 80], [330, 80], [330, 430], [100, 430]])], 1); assert "straight" in kinds(im, poly)


def test_closed_form_cut_follows_the_photo_not_the_rough_path(scene):
    im, m = scene; t = np.linspace(0, 2 * np.pi, 24, endpoint=False); body = np.stack([220 + 93 * np.cos(t), 260 + 147 * np.sin(t)], 1).tolist()
    r, tri, _ = matte.cut(im[..., ::-1], {"include": [body], "exclude": []}, 8, "closed")
    ref = m.copy(); ref[:, 300:] = 0; a = r[..., 3] / 255.; a[:, 300:] = 0
    assert np.abs(a - ref).mean() < .004
    assert np.abs(r[260, 131:134, :3].astype(int) - [220, 120, 40]).max() < 40                 # the edge holds the figure's colour, not the sky's


def test_photo_border_is_not_an_edge():
    t = matte.trimap((100, 100), {"include": [[[20, 40], [80, 40], [80, 99], [20, 99]]]}, 5); assert t[99, 50] == 1 and t[40, 50] == .5


def test_scraps_go_and_large_parts_stay():
    a = np.zeros((200, 200), "f4"); a[50:150, 50:150] = 1; a[10:12, 10:12] = 1; a[160:190, 60:90] = 1
    b, n = matte.scraps(a); assert n == 1 and b[11, 11] == 0 and b[170, 70] == 1 and b[100, 100] == 1


def test_strands_are_apart_and_in_hair_colour():
    c = np.zeros((120, 120, 4), "u1"); c[60:, :] = (60, 40, 20, 255); s = matte.strands(c, [[[60, 65], [64, 45], [75, 30]]])
    on = s[..., 3] > 150; assert on.any() and (s[on][:, :3] == (60, 40, 20)).all() and on.sum() < 200
    with pytest.raises(ValueError): matte.strands(c, [[[60, 20], [64, 10]]])


def test_recolour_keeps_lightness_and_protected_skin():
    r = np.random.default_rng(2); c = np.dstack([r.integers(90, 200, (80, 80)), np.full((80, 80), 60), np.full((80, 80), 50), np.full((80, 80), 255)]).astype("u1")
    q = {"cloth": [[[5, 5], [75, 5], [75, 75], [5, 75]]], "protect": [[[40, 0], [79, 0], [79, 79], [40, 79]]]}; o = recolour.recolour(c, q, (40, 80, 160))
    L = lambda x: cv2.cvtColor(x[..., :3], cv2.COLOR_RGB2LAB)[..., 0].astype(int); s = np.s_[15:65, 12:34]
    assert np.abs(L(o)[s] - L(c)[s]).mean() < 3 and o[s][..., 2].mean() > o[s][..., 0].mean() and (o[15:65, 48:70] == c[15:65, 48:70]).all()


def test_path_edits(tmp_path):
    import subprocess; f = str(tmp_path / "p.json"); go = lambda *a: subprocess.run([sys.executable, trace.__file__, f, *a], check=True, capture_output=True)
    go("add", "include", "0,0 10,0 10,10"); go("insert", "include", "0", "1", "5,-2"); go("move", "include", "0", "0", "1,1"); go("delete", "include", "0", "3")
    assert trace.load(f)["include"] == [[[1, 1], [5, -2], [10, 0]]]
