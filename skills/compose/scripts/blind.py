"""Which of two pictures is better, asked without saying which is which. A page on this computer only; votes stay in a file.

  python blind.py VOTES.json --set old=DIR_OR_IMAGE --set new=DIR_OR_IMAGE [--port 8765]     then open the address it prints
  python blind.py VOTES.json --score

With folders, pictures of the same name are compared. Sides and order are drawn afresh for every voter. "Same" counts as a tie.
"""
import argparse, http.server, json, os, random, secrets, sys, urllib.parse
from collections import Counter

PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Which one?</title><style>
body{margin:0;background:#161616;color:#eee;font:16px system-ui;text-align:center}main{display:flex;gap:2vw;justify-content:center;padding:2vh 2vw}
button{font:inherit;color:inherit;background:#262626;border:2px solid #444;border-radius:8px;padding:8px;cursor:pointer}button:hover,button:focus-visible{border-color:#fff}
img{display:block;max-width:44vw;max-height:80vh}</style><p id=t>Which would you post? Click it, or use the arrow keys. Down means no difference.</p><main id=m></main><button id=s>No difference</button>
<script>let q,busy;const $=i=>document.getElementById(i);async function next(){q=await(await fetch('/next?v='+v)).json();busy=0;if(q.done){$('t').textContent='Thank you. '+q.n+' votes noted.';$('m').innerHTML='';$('s').remove();return}
$('m').innerHTML=['a','b'].map(x=>`<button data-x=${x} aria-label="${x=='a'?'left':'right'} picture"><img alt="" src="/img?q=${q.id}&x=${x}"></button>`).join('');document.querySelectorAll('[data-x]').forEach(b=>b.onclick=()=>vote(b.dataset.x))}
async function vote(x){if(busy||!q||q.done)return;busy=1;await fetch('/vote',{method:'POST',headers:{'X-Blind':'1'},body:JSON.stringify({id:q.id,x})});next()}
const v=Math.random().toString(36).slice(2);$('s').onclick=()=>vote('same');onkeydown=e=>{const x={ArrowLeft:'a',ArrowRight:'b',ArrowDown:'same'}[e.key];if(x){e.preventDefault();vote(x)}};next()</script>"""


def pairs(sets):
    (a, A), (b, B) = sets.items(); ok = (".png", ".jpg", ".jpeg", ".webp")
    if os.path.isfile(A) and os.path.isfile(B): return [(os.path.basename(A), A, B)]
    n = sorted(set(os.listdir(A)) & set(os.listdir(B))); return [(f, os.path.join(A, f), os.path.join(B, f)) for f in n if f.lower().endswith(ok)]


def load(f): return json.load(open(f)) if os.path.exists(f) else []


def score(f):
    V = load(f); c = Counter(v["choice"] for v in V); print(f'{len(V)} votes by {len({v["voter"] for v in V})} voter(s): ' + ", ".join(f"{k} {n}" for k, n in c.most_common()))
    for p in sorted({v["pair"] for v in V}): print(" ", p, dict(Counter(v["choice"] for v in V if v["pair"] == p)))
    return c


def serve(f, sets, port):
    P = pairs(sets); names = list(sets); todo, open_ = {}, {}
    if not P: sys.exit("no pictures with the same name in both")

    class H(http.server.BaseHTTPRequestHandler):
        def send(self, body, kind="application/json"): self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body if isinstance(body, bytes) else json.dumps(body).encode())

        def do_GET(self):
            u = urllib.parse.urlparse(self.path); g = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
            if u.path == "/": return self.send(PAGE.encode(), "text/html; charset=utf-8")
            if u.path == "/next":
                t = todo.setdefault(g.get("v", "")[:20], random.sample(range(len(P)), len(P)))
                if not t: return self.send(dict(done=True, n=len(P)))
                k = t.pop(); q = secrets.token_hex(8); side = random.sample(names, 2); open_[q] = dict(pair=k, a=side[0], b=side[1], voter=g.get("v", "")[:20]); return self.send(dict(id=q))
            if u.path == "/img" and g.get("q") in open_ and g.get("x") in ("a", "b"):
                o = open_[g["q"]]; p = P[o["pair"]][1 + names.index(o[g["x"]])]; return self.send(open(p, "rb").read(), "image/png" if p.endswith("png") else "image/jpeg")
            self.send_error(404)

        def do_POST(self):
            if self.path != "/vote" or self.headers.get("X-Blind") != "1": return self.send_error(403)          # only the page itself may vote
            d = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 500))); o = open_.pop(d.get("id"), None)
            if not o or d.get("x") not in ("a", "b", "same"): return self.send_error(400)
            V = load(f); V.append(dict(pair=P[o["pair"]][0], choice="same" if d["x"] == "same" else o[d["x"]], left=o["a"], voter=o["voter"])); json.dump(V, open(f + ".tmp", "w"), indent=1); os.replace(f + ".tmp", f); self.send({})

        def log_message(self, *a): pass
    s = http.server.HTTPServer(("127.0.0.1", port), H); print(f"open http://127.0.0.1:{s.server_port}  ({len(P)} pairs; stop with Ctrl-C)", flush=True); return s


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("votes"); ap.add_argument("--set", action="append", default=[]); ap.add_argument("--port", type=int, default=8765); ap.add_argument("--score", action="store_true"); v = ap.parse_args()
    if v.score: score(v.votes)
    else:
        if len(v.set) != 2: ap.error("give two --set NAME=PATH")
        serve(v.votes, dict(s.split("=", 1) for s in v.set), v.port).serve_forever()
