"""Polite downloads, shared by every agent on this computer.

Limits, cool-off times and finished files live in ~/.zeuxis (or $ZEUXIS_HOME), so four agents together keep to one
site's limits and never fetch the same file twice. Locks are flock locks: a process that crashes releases them.
A refused request waits as long as the site asks (Retry-After), or 5, 10, 20, 40 s, then completes or raises Refused.
"""
import contextlib, email.utils, fcntl, hashlib, json, os, shutil, subprocess, threading, time
from urllib.parse import urlparse
import requests

VERSION = "2.0.0"
HOME = os.path.expanduser(os.environ.get("ZEUXIS_HOME", "~/.zeuxis"))
# host ending: (requests at once, seconds between requests)
POLICY = {"wikimedia.org": (2, 1.0), "openverse.org": (1, 3.5), "flickr.com": (1, 1.0), "": (3, .2)}
WAITS = (5, 10, 20, 40)
NEEDS_CONTACT = ("wikimedia.org", "artic.edu")
AGAIN = (429, 500, 502, 503, 504)


class Refused(RuntimeError):
    pass


def path(*p):
    f = os.path.join(HOME, *p)
    os.makedirs(os.path.dirname(f), mode=0o700, exist_ok=True)
    return f


def config():
    f = path("config.json")
    return json.load(open(f)) if os.path.exists(f) else {}


def key(name):
    """An API key from ~/.zeuxis/keys.env, or None. Keys are never printed or stored anywhere else."""
    f = path("keys.env")
    if not os.path.exists(f):
        return None
    if os.stat(f).st_mode & 0o077:
        os.chmod(f, 0o600)
    for line in open(f):
        k, _, v = line.strip().partition("=")
        if k.removeprefix("export ").strip() == name and v.strip():
            return v.strip().strip("\"'")


def agent():
    c = config().get("contact")
    return f"zeuxis/{VERSION} ({c})" if c else f"zeuxis/{VERSION}"


@contextlib.contextmanager
def lock(name, wait=600):
    """One holder at a time, across processes and threads."""
    f = open(path("locks", name + ".lock"), "w")
    end = time.time() + wait
    while True:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if time.time() > end:
                f.close()
                raise Refused(f"waited {wait} s for another agent to finish with {name}")
            time.sleep(.05)
    try:
        yield
    finally:
        f.close()


@contextlib.contextmanager
def heavy():
    """One heavy model at a time on this computer: two together do not fit in 8 GB. A crashed job gives up its place."""
    say = threading.Timer(3, lambda: print("waiting for another poster to finish with a model", flush=True)); say.daemon = True; say.start()
    try:
        with lock("model", wait=3600):
            say.cancel(); yield
    finally: say.cancel()


def _policy(host):
    end = max((e for e in POLICY if host.endswith(e)), key=len)
    return end or host, POLICY[end]


def _state(site, change=None):
    """Read, and optionally change, a site's shared record: when the next request may go, and any cool-off."""
    f = path("rate", site + ".json")
    with lock("rate-" + site):
        d = json.load(open(f)) if os.path.exists(f) else {"next": 0, "cool": 0}
        if change:
            change(d)
            with open(f + ".tmp", "w") as o:
                json.dump(d, o)
            os.replace(f + ".tmp", f)
    return d


@contextlib.contextmanager
def _turn(host, max_wait):
    """Wait for a free slot and the right moment for this site."""
    site, (slots, gap) = _policy(host)
    cool = _state(site)["cool"] - time.time()
    if cool > max_wait:
        raise Refused(f"{site} asked for a pause; it ends in {cool / 60:.0f} min")
    while True:                                             # any free slot will do
        for i in range(slots):
            f = open(path("locks", f"slot-{site}-{i}.lock"), "w")
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                f.close()
        else:
            time.sleep(.1)
            continue
        break
    try:
        when = {}

        def book(d):
            when["t"] = max(time.time(), d["next"], d["cool"])
            d["next"] = when["t"] + gap
        _state(site, book)
        time.sleep(max(0, when["t"] - time.time()))
        yield site
    finally:
        f.close()


def _after(r):
    v = r.headers.get("Retry-After")
    if not v:
        return None
    if v.isdigit():
        return int(v)
    t = email.utils.parsedate_to_datetime(v)
    return max(0, t.timestamp() - time.time())


def get(url, params=None, headers=None, max_wait=90, busy=None, stream=False, log=print, timeout=60):
    """One response, or Refused with the reason. busy(response) may name a refusal hidden in a normal reply."""
    host = urlparse(url).hostname
    if host.endswith(NEEDS_CONTACT) and not config().get("contact"):
        raise Refused(f"{host} needs contact details in the User-Agent: put them in {path('config.json')} as \"contact\"")
    for i in range(len(WAITS) + 1):
        why, wait = None, None
        with _turn(host, max_wait) as site:
            try:
                r = requests.get(url, params=params, headers={"User-Agent": agent(), **(headers or {})}, timeout=timeout, stream=stream)
                if r.status_code in AGAIN:
                    why, wait = f"error {r.status_code}", _after(r)
                elif r.status_code >= 400:
                    raise Refused(f"{host} said no ({r.status_code}); not trying again")
                else:
                    why = busy(r) if busy else None
                    if not why:
                        return r
            except (requests.ConnectionError, requests.Timeout) as e:
                why = type(e).__name__
            wait = wait if wait is not None else WAITS[min(i, len(WAITS) - 1)]
            if why == "error 429":                          # tell the other agents too
                _state(site, lambda d: d.update(cool=max(d["cool"], time.time() + wait)))
        if wait > max_wait:
            raise Refused(f"{host} is refusing requests ({why}) and asks for {wait / 60:.0f} min")
        if i < len(WAITS):
            log(f"  {host}: {why}, trying again in {wait:.0f} s ({i + 1} of {len(WAITS)})")
            time.sleep(wait)
    raise Refused(f"{host} still refuses after {len(WAITS) + 1} tries ({why})")


def sha256(f):
    h = hashlib.sha256()
    with open(f, "rb") as o:
        for b in iter(lambda: o.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def clone(src, dst):
    """Copy without using disk space on APFS; an ordinary copy elsewhere."""
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    t = f"{dst}.{os.getpid()}.{threading.get_ident()}.tmp"
    if subprocess.run(["cp", "-c", src, t], capture_output=True).returncode:
        shutil.copyfile(src, t)
    os.replace(t, dst)


def fetch(url, dest, log=print, headers=None, **k):
    """Download through the shared cache. dest appears only when complete. Returns its sha256."""
    u = hashlib.sha256(url.encode()).hexdigest()
    idx = path("cache", "index", u + ".json")
    with lock("get-" + u[:24], wait=1800):
        if os.path.exists(idx):
            d = json.load(open(idx))
            f = path("cache", d["file"])
            if os.path.exists(f) and os.path.getsize(f) == d["size"]:
                clone(f, dest)
                return d["sha256"]
        part = path("cache", u + ".part")
        for i in range(3):
            r = get(url, stream=True, log=log, headers=headers, **k)
            kind = r.headers.get("Content-Type", "")
            if "html" in kind or "json" in kind:
                raise Refused(f"{urlparse(url).hostname} sent a web page, not a file")
            want = int(r.headers.get("Content-Length") or 0) if "Content-Encoding" not in r.headers else 0
            try:
                with open(part, "wb") as o:
                    for b in r.iter_content(1 << 18):
                        o.write(b)
                got = os.path.getsize(part)
            except requests.RequestException:
                got = -1
            if got > 0 and (not want or got == want):
                break
            log(f"  incomplete download ({got} of {want} bytes), again")
        else:
            os.remove(part)
            raise Refused(f"{url} kept arriving incomplete")
        s = sha256(part)
        ext = os.path.splitext(urlparse(url).path)[1].lower()
        name = s + (ext if 1 < len(ext) < 6 else "")
        os.replace(part, path("cache", name))
        with open(idx + ".tmp", "w") as o:
            json.dump({"url": url, "file": name, "sha256": s, "size": got}, o)
        os.replace(idx + ".tmp", idx)
        clone(path("cache", name), dest)
        return s
