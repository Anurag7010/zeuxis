"""PhotoCraft driver: one private headless session per project, spoken to over JSON lines.

    with PC("/abs/project") as d:
        d.new(2400, 3000); d.image("work/plate.png", "Sky"); d.save("out/poster.pcraft")

Paths are relative to the project; PhotoCraft can read and write nothing else. Any command: d.x("command.id", **params);
`photocraft-cli commands <id>` prints its parameters. Four sessions at once were tested and do not touch each other.
"""
import contextlib, json, os, shutil, subprocess


class PCError(RuntimeError): pass


def find_cli():
    for p in (os.environ.get("PHOTOCRAFT_CLI"), shutil.which("photocraft-cli"), "/Applications/PhotoCraft.app/Contents/MacOS/photocraft-cli", os.path.expanduser("~/Applications/PhotoCraft.app/Contents/MacOS/photocraft-cli")):
        if p and os.path.isfile(p) and os.access(p, os.X_OK): return p
    raise PCError("PhotoCraft was not found. Install it, or set PHOTOCRAFT_CLI to its photocraft-cli.")


class PC:
    def __init__(self, root):
        self.root = os.path.abspath(root); os.makedirs(os.path.join(self.root, "work"), exist_ok=True); self.log = open(os.path.join(self.root, "work/photocraft.log"), "a"); self.n = 0
        self.p = subprocess.Popen([find_cli(), "serve", "--automation-read-root", self.root, "--automation-write-root", self.root], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log, text=True)

    def __enter__(self): return self

    def __exit__(self, *a):
        if self.p.poll() is None:
            self.p.stdin.close()
            try: self.p.wait(30)
            except subprocess.TimeoutExpired: self.p.kill()
        self.log.close()

    def call(self, method, **params):
        self.n += 1; self.p.stdin.write(json.dumps({"id": self.n, "method": method, "params": params}) + "\n"); self.p.stdin.flush()
        while True:
            line = self.p.stdout.readline()
            if not line: raise PCError(f"PhotoCraft stopped during {method}; see work/photocraft.log")
            r = json.loads(line)
            if r.get("id") == self.n:
                if not r.get("ok"): raise PCError(f"{method} {str(params)[:300]} -> {r.get('error')}")
                return r.get("result")

    def x(self, command, **params): return self.call("engine.execute", command=command, params=params)
    def new(self, w, h, depth=16, background="#000000"): return self.call("doc.new", width=w, height=h, depth=depth, background=background)
    def inspect(self): return self.call("doc.inspect")

    def save(self, path):
        os.makedirs(os.path.dirname(os.path.join(self.root, path)) or ".", exist_ok=True); return self.call("doc.save", path=path)

    def layers(self):
        out = []
        def walk(ls, parent):
            for l in ls: out.append(dict(l, parent=parent)); walk(l.get("children") or l.get("layers") or [], l["name"])
        walk(self.inspect()["layers"], None); return out

    @contextlib.contextmanager
    def group(self, name):
        """Every layer made inside the block ends up in that group."""
        before = {l["id"] for l in self.inspect()["layers"]}
        yield
        new = [l["id"] for l in self.inspect()["layers"] if l["id"] not in before]
        if new: self.x("layer.select", layers=new); self.x("layer.new.groupFromLayers", name=name)

    def image(self, path, name, blend=None, opacity=None, clip=False, mask=False):
        """Place an image, centred. mask=True turns its transparency into an editable layer mask."""
        self.call("doc.place", path=path, fit=False); self.x("layer.rasterize.smartObject"); k = {"name": name}
        if blend: k["blend"] = blend
        if opacity is not None: k["opacity"] = opacity
        if clip: k["clipped"] = True
        self.x("layer.setProps", **k)
        if mask: self.x("layer.layerMask.fromTransparency")
        return self.inspect()["activeLayer"]

    def polish(self):
        """Empty layers on top for the person who finishes it by hand."""
        self.x("layer.select", layer=self.inspect()["layers"][0]["id"])
        with self.group("99 POLISH (yours)"):
            self.x("layer.new.layer", name="1 Clean up (clone/heal, sample all layers)")
            self.x("layer.new.layer", name="2 Dodge and burn (soft white/black brush, 5-10%)", mode="Overlay", fillNeutral=True)
            self.x("layer.new.layer", name="3 Paint: stray hairs, rim strokes, dust")
