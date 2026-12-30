"""The quick picture and the layered file must be the same picture, and an effect must sit in the scene, not on it."""
import json, os, shutil, sys
import cv2, numpy as np, pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../skills/compose/scripts"))
import comp, effects, new_design


@pytest.fixture
def project(tmp_path):
    p = new_design.make("Test one", str(tmp_path), (600, 750)); yy, xx = np.mgrid[0:400, 0:300]; a = (np.hypot((xx - 150) / 130, (yy - 200) / 180) < 1).astype("u1") * 255; tex = 110 + 40 * np.sin(xx / 9) * np.cos(yy / 11)
    cv2.imwrite(p + "/assets/hero.png", np.dstack([tex * .8, tex * .9, tex, a]).astype("u1")); s = np.zeros((300, 600, 3), "u1"); cv2.line(s, (60, 150), (540, 150), (90, 190, 255), 5); cv2.imwrite(p + "/assets/sparks.png", effects.key(s, "sparks"))
    fog = np.zeros((300, 600, 3), "f4"); fog[90:210, 90:510] = 200; cv2.imwrite(p + "/assets/fog.png", effects.key(cv2.GaussianBlur(fog, (0, 0), 25).astype("u1"), "smoke"))
    q = json.load(open(p + "/scene.json")); q["lights"]["key"].update(x=300, y=230); q["lights"]["faces"].update(x=300, y=230)
    q["elements"] = [dict(name="sparks", file="assets/sparks.png", z=20, emits=True, group="effects", place=dict(scale=1, at=[300, 300])), dict(name="hero", file="assets/hero.png", z=92, form="puff", group="heroes", place=dict(scale=1, at=[300, 380])),
                     dict(name="fog", file="assets/fog.png", z=120, form="puff", thick=.3, through=.7, group="effects", place=dict(scale=1, at=[300, 560]))]
    json.dump(q, open(p + "/scene.json", "w")); return p


def test_the_layered_file_is_the_preview(project):
    c = comp.Comp(project); a = c.preview().astype("f4")
    try: files, _ = c.build("one")
    except Exception as e:
        if "not found" in str(e): pytest.skip("PhotoCraft is not installed")
        raise
    b = cv2.imread(os.path.join(project, files[2]))[..., 2::-1]; b = cv2.resize(b, a.shape[1::-1], interpolation=cv2.INTER_AREA).astype("f4"); assert np.abs(a - b).mean() < 1.5 and np.percentile(np.abs(a - b), 99) < 8
    assert not os.listdir(project + "/work/build")
    from psd_layers import records
    r = records(os.path.join(project, files[1])); assert len(r) > 8 and {"mul ", "div "} <= {m for m, _ in r}          # the PSD keeps its layers and blend modes


def test_tracked_type_sits_where_the_preview_shows_it_and_hidden_type_stays_hidden(project):
    q = json.load(open(project + "/scene.json")); font = os.path.join(os.path.dirname(__file__), "fonts", "BodoniModa.ttf")
    T = lambda n, y, **k: dict(name=n, text="EL", font="Bodoni Moda", file=font, axes=dict(wght=600, opsz=30), size=120, track=300, at=[300, y], color="#ffffff", z=200, **k)
    q["type"] = [T("shown", 150), T("hidden", 700, opacity=0)]; q["elements"] = q["elements"][1:2]; q["air"] = 0; json.dump(q, open(project + "/scene.json", "w")); c = comp.Comp(project)
    try: files, _ = c.build("typed")
    except Exception as e:
        if "not found" in str(e): pytest.skip("PhotoCraft is not installed")
        raise
    b = cv2.imread(os.path.join(project, files[2]), 0); edges = lambda m: np.where((m > 170).any(0))[0][[0, -1]]
    # the middle of the word, not its edges: a light background widens both edges alike, the fault shifts the whole word
    assert abs(edges(b[60:155]).mean() - edges(comp.letters(project, q["type"][0], 600, 750)[60:155]).mean()) <= 1
    assert not (b[600:705][comp.letters(project, q["type"][1], 600, 750)[600:705] > 200] > 170).any()


def test_a_ghosted_word_is_found_though_the_average_is_small():
    a = np.random.default_rng(0).integers(60, 70, (1500, 1200, 3)).astype("u1"); b = cv2.resize(a, (2400, 3000)); assert not comp.differs(a, b)
    cv2.putText(b, "EL", (1000, 2200), 0, 6, (130, 130, 130), 20); assert np.abs(b.astype("f4") - cv2.resize(a, (2400, 3000))).mean() < 1 and comp.differs(a, b)


def test_the_grey_picture_takes_cutouts_that_are_put_in_place(project):
    import subprocess
    out = os.path.join(project, "out/grey.png"); r = subprocess.run([sys.executable, os.path.join(os.path.dirname(comp.__file__), "scene.py"), project, "grey", out], capture_output=True, text=True); assert os.path.exists(out), r.stderr


def test_effects_have_a_place_in_depth_and_take_the_light(project):
    c = comp.Comp(project); on = c.preview().astype("f4"); q = json.load(open(project + "/scene.json"))
    def without(n): r = dict(q, elements=[e for e in q["elements"] if e["name"] != n]); json.dump(r, open(project + "/scene.json", "w")); o = comp.Comp(project).preview().astype("f4"); json.dump(q, open(project + "/scene.json", "w")); return np.abs(on - o).mean(2)
    s = without("sparks"); assert s[148:152, 110:190].max() < 2 < s[148:152, 35:50].max()              # hidden behind the hero, seen beside
    f = without("fog"); assert f[250:300, 120:180].mean() > 3                                          # in front of the hero
    m, _ = c.s.maps(c.s.el[-1]); v = m["key"]; assert v[240:260, 140:160].mean() > 1.15 * v[320:340, 140:160].mean()       # weaker further from the light


def test_an_effect_leaves_no_photo_edge():
    im = np.full((200, 300, 3), 12, "u1"); im[60:140] = 160
    for k in ("smoke", "sparks"): o = effects.key(im, k).astype("f4"); v = o[..., 3] if k == "smoke" else o[..., :3].max(2); assert max(v[0].max(), v[-1].max(), v[:, 0].max(), v[:, -1].max()) < 3 and v[100, 150] > 150


def test_lettering_is_never_mirrored_and_folders_are_private(project, tmp_path):
    q = json.load(open(project + "/scene.json")); q["elements"][1]["lettering"] = True; q["elements"][1]["place"]["flip"] = True; json.dump(q, open(project + "/scene.json", "w"))
    with pytest.raises(SystemExit, match="mirrored"): comp.Comp(project)
    with pytest.raises(SystemExit, match="already there"): new_design.make("Test one", str(tmp_path))
