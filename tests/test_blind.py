"""Votes land on the right picture whichever side it was shown, and the page never says which is which."""
import json, os, sys, threading, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../skills/compose/scripts"))
import blind


def test_votes(tmp_path):
    for n in ("old", "new"): (tmp_path / n).mkdir(); [(tmp_path / n / f"{i}.png").write_bytes(f"{n}{i}".encode()) for i in range(6)]
    f = str(tmp_path / "v.json"); s = blind.serve(f, {"old": str(tmp_path / "old"), "new": str(tmp_path / "new")}, 0); threading.Thread(target=s.serve_forever, daemon=True).start(); U = f"http://127.0.0.1:{s.server_port}"; get = lambda p: urllib.request.urlopen(U + p).read()
    while not (q := json.loads(get("/next?v=me"))).get("done"):
        assert set(q) == {"id"}; x = "a" if get(f"/img?q={q['id']}&x=a").startswith(b"new") else "b"          # always choose the new one
        urllib.request.urlopen(urllib.request.Request(U + "/vote", json.dumps({"id": q["id"], "x": x}).encode(), {"X-Blind": "1"}))
    s.shutdown(); V = json.load(open(f)); assert blind.score(f) == {"new": 6} and len({v["pair"] for v in V}) == 6
