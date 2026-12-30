"""Search open photo collections together, rank what comes back by fitness, download politely, keep the licence record.

  python find.py PROJECT search "towering cumulus cloud" --kind cloud --need 2400 --light left [--also "cumulonimbus"]
  python find.py PROJECT get NUMBER --as cloud_left        download from the last search, measure it at 100%, write the ledger
  python find.py PROJECT add FILE --as role --author A --licence L --page URL        a file the user supplied or approved
  python find.py PROJECT inspect FILE --need 1800 [--kind face]
  python find.py PROJECT credits
  python find.py sources

"category:NAME" lists a Wikimedia category: the surest way to effects and to a named thing. categories PREFIX finds names.
--need is the width in canvas pixels the element will have. --light is where the light comes from in the plan.
Without keys: Poly Haven, NASA, Met, Cleveland, Rijksmuseum, SMK, Openverse, Wikimedia (needs a contact address).
With keys in ~/.zeuxis/keys.env: Flickr, Pexels, Pixabay, Smithsonian.
"""
import argparse, html, json, os, re, shutil, sys, textwrap
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
import net
from plan import load, store

MAX_UP = {"texture": 1.0, "cloud": 1.25, "plate": 1.25, "figure": 1.25, "face": 1.5, "effect": 1.0}
GENERATED = re.compile(r"\bai[- ]?(generated|art|image|created)|generative ai|midjourney|dall[- ·]?e\b|stable diffusion|\bsdxl\b|\bflux\.1|firefly|text[- ]to[- ]image", re.I)
OPEN = re.compile(r"^(cc0|public domain|pdm|cc[- ]by([- ]sa)?\b(?![- ]n)|no known copyright|nasa|pexels|pixabay)", re.I)
DIRS = {"left": (-1, 0), "right": (1, 0), "above": (0, -1), "below": (0, 1)}
strip = lambda s: html.unescape(re.sub("<[^>]+>", "", str(s or ""))).strip()


def item(source, id, title, author, licence, page, w, h, url, thumb, about="", **k):
    return dict(source=source, id=str(id), title=strip(title)[:160], author=strip(author)[:120], licence=licence, page=page, w=int(w or 0),
                h=int(h or 0), url=url, thumb=thumb, about=strip(about)[:600], **k)


# --- sources: each takes (query, how many) and returns items whose w and h are the size that can really be fetched ---
def nasa(q, n):
    out = []
    for i in net.get("https://images-api.nasa.gov/search", dict(q=q, media_type="image", page_size=min(n * 2, 100))).json()["collection"]["items"]:
        d, L = i["data"][0], [l for l in i.get("links", []) if l.get("width")]
        text = d.get("description", "")
        if not L or re.search("copyright|©|courtesy of", text, re.I):         # NASA pages also carry other people's pictures
            continue
        b, t = max(L, key=lambda l: l["width"]), min(L, key=lambda l: abs(l["width"] - 1000))
        out.append(item("nasa", d["nasa_id"], d["title"], d.get("photographer") or "NASA/" + d.get("center", ""), "NASA (public domain)",
                        "https://images.nasa.gov/details/" + d["nasa_id"], b["width"], b["height"], b["href"], t["href"], text))
    return out[:n]


def polyhaven(q, n):
    """Skies as panoramas. The size given is what a 60 degree view yields at the largest file."""
    words = set(re.findall("[a-z]+", q.lower())) - {"cloud", "clouds", "sky", "the", "a", "from"}
    out = []
    for k, d in net.get("https://api.polyhaven.com/assets", dict(t="hdris", c="skies")).json().items():
        text = " ".join([d["name"], d.get("description", ""), " ".join(d.get("tags", []))]).lower()
        cloudy = "cloudy" in str(d.get("attributes", {}).get("weather")) or "cloud" in text
        if not cloudy or d["attributes"].get("weather") == "clear":
            continue
        w = d["max_resolution"][0] // 6
        s = sum(x in text for x in words) + 2 * k.endswith("_puresky") + ("cumulus" in text) + (w >= 2500)
        out.append((s, item("polyhaven", k, d["name"] + " (sky panorama)", ", ".join(d["authors"]), "CC0", "https://polyhaven.com/a/" + k, w, w * 3 // 4,
                            "polyhaven:" + k, f"https://cdn.polyhaven.com/asset_img/thumbs/{k}.png?width=1024&format=webp", d.get("description", ""), pano=d["max_resolution"][0])))
    return [i for _, i in sorted(out, key=lambda t: -t[0])[:n]]


def openverse(q, n):
    r = net.get("https://api.openverse.org/v1/images/", dict(q=q, license="cc0,pdm,by,by-sa", page_size=20, size="large")).json()["results"]
    out = []
    for x in r[:n]:
        lic = {"cc0": "CC0", "pdm": "Public domain"}.get(x["license"], f'CC {x["license"].upper()} {x["license_version"]}')
        i = item(x["source"], x["id"], x["title"], x["creator"], lic, x["foreign_landing_url"], x["width"], x["height"], x["url"], x["thumbnail"],
                 " ".join(t["name"] for t in x.get("tags") or []), via="openverse")
        out.append(flickr_original(i) if x["source"] == "flickr" else i)
    return out


def flickr_original(i):
    """Openverse points at Flickr's 1024 px copy. Ask Flickr for the sizes the owner allows; without a key it stays a 1024 px photo."""
    k, m = net.key("FLICKR_API_KEY"), re.search(r"flickr\.com/photos/[^/]+/(\d+)", i["page"])
    if not k:
        i["note"] = "Flickr's 1024 px copy; the original needs a Flickr key"
    elif m:
        s = net.get("https://api.flickr.com/services/rest/", dict(method="flickr.photos.getSizes", api_key=k, photo_id=m[1], format="json", nojsoncallback=1)).json()
        z = [x for x in s.get("sizes", {}).get("size", []) if x["media"] == "photo"]
        if z:
            b = max(z, key=lambda x: int(x["width"]))
            i.update(w=int(b["width"]), h=int(b["height"]), url=b["source"])
    return i


FLICKR_LICENCE = {"4": "CC BY 2.0", "5": "CC BY-SA 2.0", "7": "No known copyright", "8": "Public domain (US government)", "9": "CC0", "10": "Public domain", "11": "CC BY 4.0", "12": "CC BY-SA 4.0"}


def flickr(q, n):
    r = net.get("https://api.flickr.com/services/rest/", dict(method="flickr.photos.search", api_key=net.key("FLICKR_API_KEY"), text=q, license=",".join(FLICKR_LICENCE), sort="relevance",
                content_types=0, per_page=n * 2, extras="license,owner_name,o_dims,url_o,url_6k,url_5k,url_4k,url_3k,url_k,url_l,tags", format="json", nojsoncallback=1)).json()
    out = []
    for p in r["photos"]["photo"]:
        b = next((s for s in ("o", "6k", "5k", "4k", "3k", "k", "l") if p.get("url_" + s)), None)
        if b:
            out.append(item("flickr", p["id"], p["title"], p["ownername"], FLICKR_LICENCE[str(p["license"])], f'https://www.flickr.com/photos/{p["owner"]}/{p["id"]}',
                            p["width_" + b], p["height_" + b], p["url_" + b], p.get("url_l") or p["url_" + b], p.get("tags", "")))
    return out[:n]


def wikimedia(q, n):
    busy = lambda r: r.json()["error"]["info"] if "error" in r.json() else None          # Commons reports "too busy" with status 200
    by = dict(generator="categorymembers", gcmtitle="Category:" + q[9:].strip(), gcmtype="file", gcmlimit=min(50, n * 2)) if q.startswith("category:") else dict(generator="search", gsrnamespace=6, gsrlimit=min(50, n * 2), gsrsearch=q + " filetype:bitmap")
    r = net.get("https://commons.wikimedia.org/w/api.php", dict(action="query", format="json", maxlag=5, **by, prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=960), busy=busy).json()
    out = []
    for p in sorted(r.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0)):
        i = p["imageinfo"][0]; m = lambda k: strip(i["extmetadata"].get(k, {}).get("value"))
        out.append(item("wikimedia", p["title"], p["title"][5:], m("Artist"), m("LicenseShortName"), i["descriptionurl"], i["width"], i["height"], i["url"], i.get("thumburl"),
                        m("ImageDescription") + " " + m("Categories")))
    return out[:n]


def met(q, n):
    b = "https://collectionapi.metmuseum.org/public/collection/v1"
    ids = net.get(b + ".1/search", dict(hasImages="true", isPublicDomain="true", q=q, limit=n)).json().get("objectIDs") or []
    out = []
    for k in ids[:n]:
        o = net.get(f"{b}/objects/{k}").json()
        if o.get("isPublicDomain") and o.get("primaryImage"):
            out.append(item("met", k, o["title"], o["artistDisplayName"], "CC0", o["objectURL"], 0, 0, o["primaryImage"], o["primaryImageSmall"], o.get("medium", ""), note="size known after download"))
    return out


def cleveland(q, n):
    out = []
    for a in net.get("https://openaccess-api.clevelandart.org/api/artworks/", dict(q=q, cc0="", has_image=1, limit=n)).json()["data"]:
        i = a["images"]; b = i.get("full") or i.get("print") or i["web"]
        if b["url"].lower().endswith((".tif", ".tiff")) and i.get("print"):
            b = i["print"]                                                  # the TIFF runs to hundreds of megabytes
        out.append(item("cleveland", a["id"], a["title"], (a["creators"] or [{}])[0].get("description", ""), "CC0", a["url"], b["width"], b["height"], b["url"], i["web"]["url"], a.get("technique")))
    return out


def rijks(q, n):
    j = lambda u, **p: net.get(u, p, {"Accept": "application/ld+json"}).json()
    out = []
    for o in j("https://data.rijksmuseum.nl/search/collection", description=q, imageAvailable="true").get("orderedItems", [])[:min(n, 8)]:
        d = j(o["id"])
        if not d.get("shows"):
            continue
        v = j(d["shows"][0]["id"])
        rights = json.dumps(v.get("subject_to", "")) + json.dumps(d.get("subject_to", ""))
        if not re.search("publicdomain", rights) or not v.get("digitally_shown_by"):
            continue
        u = j(v["digitally_shown_by"][0]["id"])["access_point"][0]["id"].rsplit("/full/", 1)[0]
        s = j(u + "/info.json")
        name = next((x["content"] for x in d["identified_by"] if x["type"] == "Name"), "Untitled")
        who = ((d.get("produced_by") or {}).get("referred_to_by") or [{}])[0].get("content", "")
        out.append(item("rijksmuseum", o["id"], name, who, "Public domain", o["id"], s["width"], s["height"], u + "/full/max/0/default.jpg", u + "/full/1000,/0/default.jpg"))
    return out


def smk(q, n):
    r = net.get("https://api.smk.dk/api/v1/art/search/", dict(keys=q, filters="[public_domain:true],[has_image:true]", rows=n)).json()
    return [item("smk", i["object_number"], i["titles"][0]["title"], (i.get("artist") or [""])[0], "Public domain", "https://open.smk.dk/artwork/image/" + i["object_number"],
                 i["image_width"], i["image_height"], i["image_native"], i.get("image_thumbnail")) for i in r["items"] if i.get("image_width")]


def smithsonian(q, n):
    r = net.get("https://api.si.edu/openaccess/api/v1.0/search", dict(q=q + " AND online_media_type:Images", rows=n * 2, api_key=net.key("SMITHSONIAN_API_KEY"))).json()["response"]["rows"]
    out = []
    for x in r:
        d = x["content"]["descriptiveNonRepeating"]
        for m in d.get("online_media", {}).get("media", [])[:1]:
            z = [s for s in m.get("resources", []) if s.get("width") and "jpg" in s["url"].lower()]
            if z and m.get("usage", {}).get("access") == "CC0":
                b = max(z, key=lambda s: s["width"])
                out.append(item("smithsonian", x["id"], x["title"], d.get("data_source"), "CC0", d.get("record_link") or m["guid"], b["width"], b["height"], b["url"], m["thumbnail"]))
    return out[:n]


def pexels(q, n):
    r = net.get("https://api.pexels.com/v1/search", dict(query=q, per_page=n, size="large"), {"Authorization": net.key("PEXELS_API_KEY")}).json()["photos"]
    return [item("pexels", p["id"], p.get("alt") or q, p["photographer"], "Pexels licence", p["url"], p["width"], p["height"], p["src"]["original"], p["src"]["large"]) for p in r]


def pixabay(q, n):
    r = net.get("https://pixabay.com/api/", dict(key=net.key("PIXABAY_API_KEY"), q=q, image_type="photo", per_page=max(3, n), safesearch="true")).json()["hits"]
    out = []
    for p in r:                                             # the full size needs an approved account; otherwise the 1280 px copy is what we get
        full = p.get("imageURL")
        s = 1 if full else min(1, 1280 / max(p["imageWidth"], p["imageHeight"]))
        out.append(item("pixabay", p["id"], p["tags"], p["user"], "Pixabay licence", p["pageURL"], p["imageWidth"] * s, p["imageHeight"] * s, full or p["largeImageURL"], p["webformatURL"],
                        p["tags"] + (" AI generated" if p.get("isAiGenerated") else "")))
    return out


SOURCES = {"polyhaven": (polyhaven, None), "nasa": (nasa, None), "wikimedia": (wikimedia, None), "openverse": (openverse, None), "met": (met, None), "cleveland": (cleveland, None),
           "rijksmuseum": (rijks, None), "smk": (smk, None), "flickr": (flickr, "FLICKR_API_KEY"), "pexels": (pexels, "PEXELS_API_KEY"), "pixabay": (pixabay, "PIXABAY_API_KEY"),
           "smithsonian": (smithsonian, "SMITHSONIAN_API_KEY")}
PHOTO_ONLY = {"nasa", "polyhaven", "wikimedia", "openverse", "flickr", "pexels", "pixabay"}       # a cloud should be a photo unless asked


# --- fitness -----------------------------------------------------------------------------------------------------
def quality(g):
    """Sharpness (0 soft to 1 crisp at this size), noise in L levels, and 8-pixel block damage (1 = none)."""
    g = g.astype("f4")
    f1, f2 = g - cv2.GaussianBlur(g, (0, 0), 1), cv2.GaussianBlur(g, (0, 0), 1) - cv2.GaussianBlur(g, (0, 0), 3)
    e1, e2 = (np.maximum(cv2.blur(f * f, (32, 32))[16:-16:32, 16:-16:32].ravel(), 0) for f in (f1, f2))   # blur can round below 0
    busy = e2 >= np.percentile(e2, 85)
    noise = float(np.sqrt(np.percentile(e1, 10)))
    sharp = float(np.clip(np.sqrt(np.clip(e1[busy] - noise ** 2, 0, None).mean() / (e2[busy].mean() + 1e-3)) / .75, 0, 1))
    d = np.abs(np.diff(g, axis=1)).mean(0)
    block = float(d[7::8].mean() / (np.delete(d, np.s_[7::8]).mean() + 1e-3))
    return {"sharp": round(sharp, 2), "noise": round(noise, 1), "blocks": round(block, 2)}


def subject(im, kind):
    """Rough subject mask on a small image: clouds are bright and grey against blue; anything else differs from the border."""
    a = cv2.cvtColor(im.astype("f4") / 255, cv2.COLOR_BGR2LAB)
    if kind == "cloud":
        v = a[..., 0] + 1.2 * a[..., 2]
    else:
        b = np.concatenate([a[:6].reshape(-1, 3), a[:, :6].reshape(-1, 3), a[:, -6:].reshape(-1, 3)])
        v = np.sqrt((((a - np.median(b, 0)) / (b.std(0) + 4)) ** 2).sum(2))
    v = cv2.GaussianBlur(v, (0, 0), 1.5)
    u = np.clip((v - v.min()) / (np.ptp(v) + 1e-6) * 255, 0, 255).astype("u1")
    t, m = cv2.threshold(u, 0, 1, cv2.THRESH_OTSU)
    p = m.mean()
    sep = p * (1 - p) * (u[m > 0].mean() - u[m == 0].mean()) ** 2 / (u.var() + 1e-6) if 0 < p < 1 else 0
    return m, float(sep)


def look(im, kind, want):
    """What a small copy can tell: light direction, whether the subject is cut off, how clearly it leaves the background."""
    s = 360 / max(im.shape[:2]); im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    m, sep = subject(im, kind)
    L = cv2.GaussianBlur(cv2.cvtColor(im.astype("f4") / 255, cv2.COLOR_BGR2LAB)[..., 0], (0, 0), 4)
    r = {"separation": round(sep, 2), "cut": [], "light": None, "agrees": None}
    if .02 < m.mean() < .98:
        for n, e in (("left", m[:, :3]), ("right", m[:, -3:]), ("top", m[:3]), ("bottom", m[-3:])):
            if e.mean() > .35: r["cut"].append(n)
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        k = 1 + st[1:, 4].argmax(); y, x = np.where(lab == k)
        if len(x) > 400:                                    # brightness slope across the largest mass points at the light
            X = np.stack([(x - x.mean()) / (np.ptp(x) + 1), (y - y.mean()) / (np.ptp(y) + 1), np.ones(len(x))], 1)
            c, *_ = np.linalg.lstsq(X, L[y, x], rcond=None)
            power = float(np.hypot(c[0], c[1]))
            r["light"] = {"x": round(float(c[0]) / (power + 1e-6), 2), "y": round(float(c[1]) / (power + 1e-6), 2), "strength": round(power, 1)}
            if want is not None and power > 4:
                r["agrees"] = round(max(float(np.dot(w, c[:2]) / power) for w in want), 2)
    row = np.abs(cv2.Sobel(cv2.GaussianBlur(L, (0, 0), 2), cv2.CV_32F, 0, 1).mean(1)); row[:12] = row[-12:] = 0
    r["horizon"] = round(float(row.argmax() / len(row)), 2) if row.max() > 6 * np.median(row) + 1 else None
    return r


STOP = {"the", "a", "an", "of", "from", "with", "and", "in", "on", "at", "lit", "side"}


def words(t):
    return {w.rstrip("s") for w in re.findall("[a-z]{3,}", t.lower())} - STOP


def relevant(i, queries):
    """0 to 1: how much of the best-matching query is in the title (full weight) or the description (half)."""
    t, a = words(i["title"]), words(i["about"])
    return max(sum(1 if w in t else .5 if w in a else 0 for w in q) / max(len(q), 1) for q in map(words, queries))


def like_cloud(im):
    """0 to 1: pale grey masses in a sky. Diagrams, space black and strong colours score low."""
    a = cv2.cvtColor(cv2.resize(im, (160, 120), interpolation=cv2.INTER_AREA).astype("f4") / 255, cv2.COLOR_BGR2LAB)
    L, x, y = a[..., 0], a[..., 1], a[..., 2]
    pale = float(((L > 55) & (np.hypot(x, y) < 22)).mean())
    odd = float((((L < 4) | ((np.hypot(x, y) > 38) & (y > -20)))).mean())
    return float(np.clip(pale / .2, 0, 1) * np.clip(1.2 - 3 * odd, 0, 1))


def on_black(im):
    """1 when smoke, rain or sparks sit on a black ground and can simply be added as light; 0 for an ordinary photo."""
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY) / 255.; b = max(4, g.shape[0] // 20); edge = np.concatenate([g[:b].ravel(), g[:, :b].ravel(), g[:, -b:].ravel()])
    return float(np.clip((.32 - np.median(edge)) / .22, 0, 1) * np.clip((np.percentile(g, 98) - .3) / .3, 0, 1) * np.clip((np.mean(g < .12) - .15) / .3, 0, 1))


def score(i, kind, need, want, queries=()):
    """0 to 100, and every reason in words. Unknown facts score half and say so."""
    why, s, lim = [], 0, MAX_UP[kind]
    m = relevant(i, queries) if queries and kind != "effect" else 1          # an effect is judged by its picture: titles lie
    if i.get("cloudlike") is not None:
        m = (.4 + .6 * m) * i["cloudlike"]
    s += 25 * m; why.append("matches the search" if m > .7 else "partly matches" if m > .4 else "WEAK MATCH")
    up = need / i["w"] if i["w"] else None
    if up is None: s += 11; why.append("size unknown")
    else:
        s += 22 if up <= lim else 22 * .5 * float(np.clip(1.6 - .6 * up / lim, 0, 1))
        why.append(f"enlarge {up:.2f}x" + (f" (limit {lim}x)" if up > lim else ""))
    q = i.get("quality")
    if q:
        v = q["sharp"] * np.clip(1.3 - q["noise"] / 10, .3, 1) * np.clip(2.1 - q["blocks"], .3, 1)
        s += 13 * float(v); why.append(f'sharp {q["sharp"]:.2f}, noise {q["noise"]:.0f}' + (f', blocks {q["blocks"]:.2f}' if q["blocks"] > 1.15 else "") + ("" if q.get("full") else " (small copy)"))
    else: s += 6; why.append("quality not measured")
    k = i.get("look")
    if not k: return round((s + 20) * (.55 + .45 * m)), why + ["no preview"]
    if want is None or k["agrees"] is None: s += 7; why.append("light direction unclear" if want is not None else "")
    else: s += 15 * (k["agrees"] + 1) / 2; why.append(f'light {"agrees" if k["agrees"] > .5 else "partly" if k["agrees"] > 0 else "from the wrong side"}')
    bad = [c for c in k["cut"] if not (kind in ("cloud", "face", "figure") and c == "bottom")] if kind not in ("texture", "plate") and not i.get("pano") else []
    s += 10 * max(0, 1 - len(bad) / 2); why.append("cut off " + "/".join(bad) if bad else "complete")
    s += 5 * float(np.clip((k["separation"] - .4) / .4, 0, 1)); why.append("clear edge" if k["separation"] > .7 else "weak edge" if k["separation"] < .5 else "fair edge")
    above = i["source"] == "nasa" and re.search("iss|earth observ|orbit|shuttle|aircraft|expedition|crew|satellite|hurricane", i["id"] + i["title"] + i["about"], re.I)
    s += 0 if above else 10; why.append("SEEN FROM ABOVE" if above else f'horizon at {k["horizon"]:.0%}' if k["horizon"] else "no horizon seen")
    return round(s * (.55 + .45 * m)), [w for w in why if w]              # a perfect photo of the wrong thing is still wrong


def reject(i):
    if GENERATED.search(i["title"] + " " + i["about"]): return "generated image"
    if not OPEN.match(i["licence"] or ""): return "licence not open or unclear: " + (i["licence"] or "none given")
    if not i["page"] or not i["url"]: return "no page to credit"
    if re.search("watermark", i["about"], re.I): return "carries a watermark, which may not be removed"


def picture(url):
    a = cv2.imdecode(np.frombuffer(net.get(url, log=lambda *_: 0).content, "u1"), cv2.IMREAD_COLOR)
    if a is None: raise ValueError("not a picture")
    return a


def search(project, queries, kind="cloud", need=2400, light=None, n=12, sources=None, art=False):
    want = None if light is None else [np.array(DIRS[d], float) for d in (("left", "right") if light == "side" else light.split(","))]
    want = [np.sum(want, 0) / np.linalg.norm(np.sum(want, 0))] if want and light != "side" else want
    names = sources or [s for s, (_, k) in SOURCES.items() if (not k or net.key(k)) and (art or kind not in ("cloud", "plate", "face", "effect") or s in PHOTO_ONLY)]
    report, found = {}, {}

    def ask(s):
        got = []
        for q in queries:
            try: got += SOURCES[s][0](q, n)
            except Exception as e:                          # one site being down must not stop the others, but it is reported
                report[s] = f"{type(e).__name__}: {e}"; break
        return s, got
    with ThreadPoolExecutor(8) as ex:
        for s, got in ex.map(ask, names):
            report.setdefault(s, f"{len(got)} found")
            for i in got: found.setdefault(i["url"], i)
    refused = [(i["title"][:60], w) for i in found.values() if (w := reject(i))]
    keep = [i for i in found.values() if not reject(i)]

    def judge(i):
        try:
            im = picture(i["thumb"])
            if i.get("pano"): im = im[:im.shape[1] // 4]            # only the sky half; Poly Haven adds sample balls below
            i["_im"] = im
            if kind == "cloud": i["cloudlike"] = round(like_cloud(im), 2)
            if kind == "effect": i["cloudlike"] = round(on_black(im), 2)
            i["quality"], i["look"] = quality(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)), look(im, kind, want)
        except Exception as e: i["note"] = (i.get("note", "") + f" no preview ({type(e).__name__})").strip()
        i["score"], i["why"] = score(i, kind, need, want, queries)
        return i
    with ThreadPoolExecutor(8) as ex: keep = sorted(ex.map(judge, keep), key=lambda i: -i["score"])
    seen, unique = set(), []
    for i in keep:                                          # a burst of the same scene is one candidate
        t = (i["source"], re.sub(r"[\W\d]+", " ", i["title"].lower()).strip() or i["id"])
        if t not in seen: seen.add(t); unique.append(i)
    keep = unique
    os.makedirs(os.path.join(project, "work/find"), exist_ok=True)
    slug = re.sub("[^a-z0-9]+", "-", queries[0].lower()).strip("-")
    contact(keep[:30], os.path.join(project, f"work/find/{slug}.png"))
    for i in keep: i.pop("_im", None)
    d = {"queries": queries, "kind": kind, "need": need, "light": light, "sources": report, "rejected": refused, "items": keep}
    store(project, f"work/find/{slug}.json", d); store(project, "work/find/last.json", d)
    return d, os.path.join(project, f"work/find/{slug}.png")


def contact(items, out, cols=5, w=400, h=330):
    tiles = []
    for k, i in enumerate(items):
        t = np.full((h, w, 3), 30, "u1"); im = i.get("_im")
        if im is not None:
            s = min((w - 6) / im.shape[1], (h - 84) / im.shape[0]); im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA); t[:im.shape[0], :im.shape[1]] = im
        put = lambda s, y, c=(210, 210, 210), z=.42: cv2.putText(t, s.encode("ascii", "replace").decode(), (4, y), 0, z, c, 1, cv2.LINE_AA)
        put(f'{k}  score {i["score"]}   {i["w"]}x{i["h"]}  {i["source"]}  {i["licence"][:22]}', h - 66, (120, 230, 255), .45)
        text = textwrap.wrap(", ".join(i["why"]), 58) + ["", ""]; put(text[0], h - 46); put(text[1], h - 28); put((i.get("note") or i["title"])[:60], h - 10, (150, 150, 150)); tiles.append(t)
    if not tiles: tiles = [np.full((h, w, 3), 30, "u1")]
    while len(tiles) % cols: tiles.append(np.full((h, w, 3), 30, "u1"))
    cv2.imwrite(out, np.vstack([np.hstack(tiles[r:r + cols]) for r in range(0, len(tiles), cols)]))


def record(project, role, **e):
    if not e.get("licence") or not e.get("page") or not e.get("author"): raise SystemExit("the ledger needs an author, a licence and a page; without them the file cannot be used")
    os.makedirs(os.path.join(project, "assets"), exist_ok=True)
    d = load(project, "assets/ledger.json", {"_": 0}); d.pop("_", None); d[role] = e; store(project, "assets/ledger.json", d)


def inspect(f, need, kind):
    im = cv2.imread(f)
    if im is None: raise SystemExit(f"cannot read {f}")
    h, w = im.shape[:2]; c = min(h, w, 1600); y, x = (h - c) // 2, (w - c) // 2
    q = quality(cv2.cvtColor(im[y:y + c, x:x + c], cv2.COLOR_BGR2GRAY)); up = need / w
    q.update(full=True, w=w, h=h, enlarge=round(up, 2), ok=up <= MAX_UP[kind])
    return q


def get(project, k, role, size="8k", sheet="last"):
    d = load(project, f"work/find/{sheet}.json"); i = d["items"][k]; url = i["url"]
    if url.startswith("polyhaven:"):
        f = net.get("https://api.polyhaven.com/files/" + i["id"]).json(); size = size if size in f["hdri"] else max(f["hdri"], key=lambda s: int(s[:-1]))
        url = f["hdri"][size]["hdr"]["url"]
    if i["source"] == "nasa":                                     # the search guesses the ending (.jpg); the asset list knows it (.JPG, .tif)
        L = [x["href"] for x in net.get("https://images-api.nasa.gov/asset/" + i["id"]).json()["collection"]["items"]]; url = next((u for u in L if "~orig." in u and not u.lower().endswith((".tif", ".tiff"))), url).replace("http://", "https://")
    dest = f"assets/src/{role}{os.path.splitext(url.split('?')[0])[1].lower() or '.jpg'}"
    s = net.fetch(url, os.path.join(project, dest), headers={"Authorization": net.key("PEXELS_API_KEY")} if i["source"] == "pexels" else None)
    q = None if dest.endswith(".hdr") else inspect(os.path.join(project, dest), d["need"], d["kind"])
    record(project, role, file=dest, title=i["title"], author=i["author"] or "unknown", licence=i["licence"], page=i["page"], source=i["source"], w=q["w"] if q else int(size[:-1]) * 1024, h=q["h"] if q else int(size[:-1]) * 512, sha256=s)
    return dest, q, i["title"]


def credits(project):
    d = load(project, "assets/ledger.json"); out = [f'{r}: {e["title"]} by {e["author"]} ({e["licence"]}) {e["page"]}' for r, e in d.items()]
    L = " ".join(e["licence"].upper() for e in d.values())
    if "BY-SA" in L or "BY SA" in L: out.append("CC BY-SA is in use: the finished poster must be shared under the same licence.")
    if "BY" in L: out.append("Attribution is required for each CC BY photo wherever the poster is shown.")
    bad = [r for r, e in d.items() if "not cleared" in e["licence"].lower()]
    if bad: out.append("NOT CLEARED, personal use only: " + ", ".join(bad))
    return out


if __name__ == "__main__":
    if sys.argv[1:2] == ["categories"]:
        r = net.get("https://commons.wikimedia.org/w/api.php", dict(action="query", format="json", list="allcategories", acprefix=sys.argv[2][:1].upper() + sys.argv[2][1:], acmin=8, aclimit=60, acprop="size")).json()
        sys.exit(print("\n".join(f'{c["files"]:5} {c["*"]}' for c in r["query"]["allcategories"] if c["files"])))
    if sys.argv[1:] == ["sources"]:
        for s, (_, k) in SOURCES.items(): print(f'{s:13}{"ready" if not k or net.key(k) else "needs " + k}' + ("  (needs a contact address)" if s == "wikimedia" and not net.config().get("contact") else ""))
        sys.exit()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("project"); s = ap.add_subparsers(dest="c", required=True)
    a = s.add_parser("search"); a.add_argument("query"); a.add_argument("--also", action="append", default=[]); a.add_argument("--kind", choices=MAX_UP, default="plate"); a.add_argument("--need", type=int, required=True)
    a.add_argument("--light", help="left, right, above, below, side, or two joined by a comma"); a.add_argument("--n", type=int, default=12); a.add_argument("--sources"); a.add_argument("--art", action="store_true", help="include museum collections")
    a = s.add_parser("get"); a.add_argument("number", type=int); a.add_argument("--as", dest="role", required=True); a.add_argument("--size", default="8k", help="panoramas only"); a.add_argument("--from", dest="sheet", default="last", help="name of an earlier sheet, if you searched again since")
    a = s.add_parser("add"); a.add_argument("file"); a.add_argument("--as", dest="role", required=True)
    for k in ("author", "licence", "page"): a.add_argument("--" + k, required=True)
    a = s.add_parser("inspect"); a.add_argument("file"); a.add_argument("--need", type=int, required=True); a.add_argument("--kind", choices=MAX_UP, default="plate")
    s.add_parser("credits"); v = ap.parse_args()
    if v.c == "search":
        d, sheet = search(v.project, [v.query, *v.also], v.kind, v.need, v.light, v.n, v.sources.split(",") if v.sources else None, v.art)
        for q, r in d["sources"].items(): print(f"{q:13}{r}")
        for t, w in d["rejected"][:12]: print(f"rejected: {t} ({w})")
        for k, i in enumerate(d["items"][:30]): print(f'{k:3} {i["score"]:3}  {i["w"]}x{i["h"]:<6}{i["source"]:12}{i["licence"][:20]:21}{", ".join(i["why"])}')
        print("look at", sheet)
    elif v.c == "get":
        f, q, t = get(v.project, v.number, v.role, v.size, v.sheet); print("saved", f, "|", t, "|", q or "")
        if q and not q["ok"]: print(f'TOO SMALL: needs {q["enlarge"]}x enlargement. Ask for a better file; if there is none, use it and say so in the report.')
    elif v.c == "add":
        dest = f"assets/src/{v.role}{os.path.splitext(v.file)[1].lower()}"; p = os.path.join(v.project, dest)
        if os.path.abspath(v.file) != os.path.abspath(p): os.makedirs(os.path.dirname(p), exist_ok=True); shutil.copyfile(v.file, p)
        h, w = cv2.imread(p).shape[:2]; record(v.project, v.role, file=dest, title=os.path.basename(v.file), author=v.author, licence=v.licence, page=v.page, w=w, h=h, sha256=net.sha256(p)); print("recorded", dest, f"{w}x{h}")
    elif v.c == "inspect": print(inspect(v.file, v.need, v.kind))
    else: print("\n".join(credits(v.project)))
