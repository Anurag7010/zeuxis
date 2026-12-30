import json, os, sys
import cv2
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "compose", "scripts"))
import find, net, pano


def item(title="Towering cumulus cloud", w=4000, licence="CC0", about="", source="flickr", url="u", **k):
    return find.item(source, title, title, "Ann", licence, "https://example.org/p", w, w * 3 // 4, url, "thumb", about, **k)


def cloud(lit="left", cut=False):
    """A pale round cloud on blue sky, brighter on one side."""
    y, x = np.mgrid[0:300, 0:400].astype("f4"); cx = 30 if cut else 200
    a = 1 / (1 + np.exp((np.hypot((x - cx) / 1.3, y - 160) - 80) / 4))
    g = 190 + (cx - x) * .5 * (1 if lit == "left" else -1)
    im = np.dstack([np.full_like(x, 170), np.full_like(x, 110), np.full_like(x, 60)]) * (1 - a[..., None]) + np.dstack([g] * 3) * a[..., None]
    return im.clip(0, 255).astype("u1")


def test_generated_and_unclear_pictures_are_refused():
    assert find.reject(item(about="smoke overlay, AI generated")) == "generated image"
    assert find.reject(item(title="Midjourney sky"))
    for bad in ("CC BY-NC 2.0", "CC BY-ND 4.0", "", None, "all rights reserved"):
        assert "licence" in find.reject(item(licence=bad))
    for ok in ("CC0", "CC BY 2.0", "CC BY-SA 4.0", "Public domain", "NASA (public domain)"):
        assert not find.reject(item(licence=ok))
    assert not find.reject(item(title="Rain clouds, Dublin", about="daily fair hair"))          # no false alarm on "ai" inside words


def test_light_and_cut_off():
    left = [np.array([-1., 0])]
    assert find.look(cloud("left"), "cloud", left)["agrees"] > .8 and find.look(cloud("right"), "cloud", left)["agrees"] < -.8
    assert find.look(cloud(cut=True), "cloud", left)["cut"] == ["left"] and find.look(cloud(), "cloud", left)["cut"] == []


def test_score_prefers_large_and_relevant(monkeypatch):
    def s(i, im=cloud("left")):
        i["look"], i["quality"], i["cloudlike"] = find.look(im, "cloud", [np.array([-1., 0])]), {"sharp": .9, "noise": 0, "blocks": 1}, find.like_cloud(im)
        return find.score(i, "cloud", 2400, [np.array([-1., 0])], ["towering cumulus cloud"])
    big, small, wrong = s(item()), s(item(w=1024)), s(item(title="Rocket on the pad"))
    assert big[0] > small[0] > 0 and big[0] > wrong[0] + 10 and any("limit 1.25x" in w for w in small[1]) and "matches the search" not in wrong[1]


def test_flickr_copy_ranks_as_1024_without_a_key_and_as_original_with_one(monkeypatch):
    i = lambda: item(w=1024) | {"page": "https://www.flickr.com/photos/47445767@N05/50201136106"}
    monkeypatch.setattr(net, "key", lambda k: None)
    assert find.flickr_original(i())["w"] == 1024 and "needs a Flickr key" in find.flickr_original(i())["note"]
    sizes = {"sizes": {"size": [{"width": "1024", "height": "759", "source": "b", "media": "photo"}, {"width": "5472", "height": "3648", "source": "o", "media": "photo"}]}}
    monkeypatch.setattr(net, "key", lambda k: "x"); monkeypatch.setattr(net, "get", lambda *a, **k: type("R", (), {"json": lambda s: sizes})())
    assert find.flickr_original(i())["w"] == 5472 and find.flickr_original(i())["url"] == "o"


def test_one_source_down_is_reported_not_fatal(tmp_path, monkeypatch):
    def down(q, n): raise net.Refused("closed today")
    monkeypatch.setattr(find, "SOURCES", {"a": (down, None), "b": (lambda q, n: [item(url="1"), item(url="2"), item(title="AI generated cloud", url="3")], None)})
    monkeypatch.setattr(find, "PHOTO_ONLY", {"a", "b"}); monkeypatch.setattr(find, "picture", lambda u: cloud())
    d, sheet = find.search(str(tmp_path), ["cumulus cloud"], light="left")
    assert "closed today" in d["sources"]["a"] and len(d["items"]) == 1 and len(d["rejected"]) == 1 and os.path.exists(sheet)     # duplicates joined


def test_quality_tells_soft_from_crisp():
    r = np.random.default_rng(1).integers(0, 2, (100, 130)).astype("u1") * 180
    crisp = cv2.resize(r, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST); soft = cv2.GaussianBlur(crisp, (0, 0), 3)
    assert find.quality(crisp)["sharp"] > find.quality(soft)["sharp"] + .3


def test_ledger_needs_everything(tmp_path):
    with pytest.raises(SystemExit): find.record(str(tmp_path), "x", author="A", licence="", page="p")
    find.record(str(tmp_path), "x", file="f", title="t", author="A", licence="CC BY-SA 4.0", page="p")
    assert any("same licence" in l for l in find.credits(str(tmp_path)))


def test_pano_light_and_direction():
    im = np.full((512, 1024, 3), .2, "f4"); im[100:104, 768:772] = 500                    # sun a quarter turn right, 54 degrees up
    y, p, _ = pano.sun(im)
    assert abs(y - 90) < 2 and abs(p - 54) < 2
    assert pano.light_in_view((y, p), 0, 0)[0] > .5 and pano.light_in_view((y, p), 180, 0)[0] < -.5 and pano.light_in_view((y, p), 0, 0)[1] < -.7
    v = pano.view(im, y, p, 40, (201, 201)); assert v[100, 100].min() > 230 and v[5, 5].max() < v[100, 100].min()       # looking at the sun puts it in the middle
