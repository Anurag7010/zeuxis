"""Light has to obey geometry. Synthetic shapes, no model."""
import json, os, sys
import cv2, numpy as np, pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../skills/compose/scripts"))
import dials, form, scene

W, H = 600, 800
ball = lambda x, y, r: cv2.circle(np.zeros((H, W, 4), "u1"), (x, y), r, (128, 128, 128, 255), -1, cv2.LINE_AA)


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("ZEUXIS_HOME", str(tmp_path / "home")); monkeypatch.setattr(form.net, "HOME", str(tmp_path / "home"))
    def make(els, burst_z=200, **light):
        full = np.full((H, W, 4), 128, "u1"); full[..., 3] = 255; out = []
        for n, im, z, g in els: cv2.imwrite(str(tmp_path / f"{n}.png"), full if im is None else im); out.append(dict(name=n, file=f"{n}.png", z=z, group=g, form="flat" if im is None else "puff"))
        L = dict(burst=dict(dict(x=300, y=400, z=burst_z, size=40, reach=500, colour=[1, .8, .5], strength=2, dial="light_source_brightness"), **light), glow=dict(x=300, y=400, z=700, size=300, reach=600, colour=[1, 1, 1], strength=1, dial="light_on_faces", on=["heroes"], shadows=False))
        json.dump(dict(canvas=[W, H], lights=L, elements=out), open(tmp_path / "scene.json", "w")); dials.init(str(tmp_path)); return str(tmp_path)
    return make


def test_each_ball_is_lit_on_the_side_that_faces_the_light(project):
    els = [("left", ball(120, 400, 60), 100, "a"), ("right", ball(480, 400, 60), 100, "a"), ("above", ball(300, 150, 60), 100, "a")]; s = scene.Scene(project(els))
    m = {e["name"]: s.maps(e)[0]["burst"] for e in s.el}; at = lambda n, x, y: m[n][y // 2, x // 2]
    assert at("left", 165, 400) > 2 * at("left", 75, 400) and at("right", 435, 400) > 2 * at("right", 525, 400) and at("above", 300, 195) > 2 * at("above", 300, 105)


def test_shadows_fall_away_from_the_light_and_only_from_things_between(project):
    s = scene.Scene(project([("frame", None, 0, "frame"), ("cloud", ball(400, 400, 40), 100, "clouds")])); sh = s.maps(s.el[0])[1]
    assert sh[200, 250] > .5 and sh[200, 250] > sh[200, 170] + .3                          # beyond the cloud, not between it and the light
    s = scene.Scene(project([("frame", None, 0, "frame"), ("cloud", ball(400, 400, 40), 500, "clouds")])); assert s.maps(s.el[0])[1].max() < .05


def test_a_light_behind_reaches_edges_and_one_in_front_reaches_the_face(project):
    s = scene.Scene(project([("hero", ball(180, 400, 80), 500, "heroes")])); m, _ = s.maps(s.el[0]); assert m["burst"][200, 90] < .05 < m["glow"][200, 90]


def test_source_brightness_leaves_the_face_light_alone(project):
    p = project([("sky", None, -100, "sky"), ("hero", ball(180, 400, 80), 500, "heroes")]); s = scene.Scene(p); a = s.maps(s.el[1])[0]["glow"], s.strength(s.lights["glow"]), s.source()[0].max()
    dials.turn(p, "light_source_brightness", 1.6, "brighter burst please"); s = scene.Scene(p); b = s.maps(s.el[1])[0]["glow"], s.strength(s.lights["glow"]), s.source()[0].max()
    assert (a[0] == b[0]).all() and a[1] == b[1] and b[2] > a[2]


def test_rays_are_uneven_and_broken_by_clouds():
    c = np.zeros((400, 300), "f4"); cv2.circle(c, (190, 200), 14, 1, -1); L = dict(x=300, y=400, reach=900, size=60); r = scene.rays(L, c, c * 0); assert r[200, 240] < .8 * r[200, 60]


def test_old_light_is_read_and_weakened_within_the_cap():
    b = ball(300, 400, 200); h, n = form._round((b[..., 3] > 127).astype("f4"), 200), None; n = form.normals(h * 1.0); d = np.array([.7, 0, .7]); m = (b[..., 3] / np.float32(255))
    lin = (.1 + .5 * np.clip(n @ d, 0, 1)) * m; im = np.dstack([(lin ** (1 / 2.2) * 255).astype("u1")] * 3); e = form.existing_light(im, m, n)
    assert e["side"][0] > .9 and e["explains"] > .6
    g = form.weaken(e, m); assert g[400, 420] < g[400, 180] and np.abs(np.log2(g)).max() <= .36


def test_a_part_of_a_shadow_is_the_same_as_the_whole(project):
    s = scene.Scene(project([("frame", None, 0, "frame"), ("cloud", ball(400, 400, 40), 100, "clouds")])); l = dict(s.lights["burst"], size=200); c = s.over(s.el[0]); whole = scene.shadow(l, 0, c); part = scene.shadow(l, 0, c, (120, 300, 60, 260))
    assert whole.max() > .3 and np.abs(whole[120:300, 60:260] - part[120:300, 60:260]).max() < .02 and not part[:120].any()


def test_form_is_cached(project, monkeypatch):
    project([]); b = ball(200, 200, 50); a = form.form(b, "puff")[0]; monkeypatch.setattr(form, "_round", None); assert np.allclose(a, form.form(b, "puff")[0])
