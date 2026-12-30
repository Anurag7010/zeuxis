import http.server, json, os, subprocess, sys, threading, time
import pytest

SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "compose", "scripts")
sys.path.insert(0, SCRIPTS)
import net

HITS, LIVE, PEAK = [], [0], [0]
BODY = b"\xff\xd8" + b"x" * 300000


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        LIVE[0] += 1; PEAK[0] = max(PEAK[0], LIVE[0]); HITS.append((self.path, time.time()))
        n = sum(p == self.path for p, _ in HITS)
        try:
            if self.path.startswith("/twice") and n <= 2 or self.path == "/never" or self.path == "/tomorrow":
                self.send_response(429); self.send_header("Retry-After", "80000" if self.path == "/tomorrow" else "1"); self.end_headers(); return
            if self.path == "/gone":
                self.send_response(403); self.end_headers(); return
            time.sleep(.15)
            self.send_response(200); self.send_header("Content-Type", "text/html" if self.path == "/page" else "image/jpeg")
            cut = self.path == "/short" and n == 1
            self.send_header("Content-Length", str(len(BODY))); self.end_headers(); self.wfile.write(BODY[:1000] if cut else BODY)
        finally:
            LIVE[0] -= 1


@pytest.fixture
def site(tmp_path, monkeypatch):
    HITS.clear(); PEAK[0] = 0
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(net, "HOME", str(tmp_path / "home")); monkeypatch.setattr(net, "WAITS", (1, 1, 1))
    yield f"http://127.0.0.1:{s.server_port}"
    s.shutdown()


def test_refused_then_completes(site, tmp_path):
    t = time.time(); f = str(tmp_path / "a.jpg")
    net.fetch(site + "/twice.jpg", f)
    assert open(f, "rb").read() == BODY and time.time() - t >= 2 and len(HITS) == 3


def test_refused_for_good_fails_cleanly(site, tmp_path):
    f = str(tmp_path / "b.jpg")
    with pytest.raises(net.Refused, match="still refuses after 4 tries"):
        net.fetch(site + "/never", f)
    assert not os.path.exists(f) and len(HITS) == 4


def test_long_pause_is_respected_by_the_next_call_too(site, tmp_path):
    for _ in range(2):
        with pytest.raises(net.Refused):
            net.get(site + "/tomorrow")
    assert len(HITS) == 1                                   # the second call never reached the site


def test_no_means_no(site):
    with pytest.raises(net.Refused, match="not trying again"):
        net.get(site + "/gone")
    assert len(HITS) == 1


def test_web_page_and_short_file_are_not_accepted(site, tmp_path):
    with pytest.raises(net.Refused, match="web page"):
        net.fetch(site + "/page", str(tmp_path / "p.jpg"))
    net.fetch(site + "/short", str(tmp_path / "s.jpg"))
    assert os.path.getsize(tmp_path / "s.jpg") == len(BODY)


def test_wikimedia_needs_contact(site):
    with pytest.raises(net.Refused, match="contact"):
        net.get("https://commons.wikimedia.org/w/api.php")


def test_four_agents_one_download_and_site_limit(site, tmp_path):
    code = "import sys;sys.path.insert(0,sys.argv[1]);import net;net.fetch(sys.argv[2]+'/one.jpg',sys.argv[3]+'/one.jpg');net.fetch(sys.argv[2]+sys.argv[4],sys.argv[3]+'/own.jpg')"
    ps = [subprocess.Popen([sys.executable, "-c", code, SCRIPTS, site, str(tmp_path / f"agent{i}"), f"/own{i}.jpg"], env={**os.environ, "ZEUXIS_HOME": net.HOME}) for i in range(4)]
    assert [p.wait(60) for p in ps] == [0] * 4
    assert sum(p == "/one.jpg" for p, _ in HITS) == 1 and len(HITS) == 5 and PEAK[0] <= 3
    assert all(os.path.getsize(tmp_path / f"agent{i}" / f) == len(BODY) for i in range(4) for f in ("one.jpg", "own.jpg"))


def test_keys_file_is_made_private(site):
    f = net.path("keys.env"); open(f, "w").write("export PEXELS_API_KEY='abc'\n"); os.chmod(f, 0o644)
    assert net.key("PEXELS_API_KEY") == "abc" and net.key("OTHER") is None and os.stat(f).st_mode & 0o077 == 0
