"""Several posters at once: the model queue, shared notes, and tidying that never touches files it did not make."""
import json, os, subprocess, sys, time
S = os.path.abspath(os.path.join(os.path.dirname(__file__), "../skills/compose/scripts")); sys.path.insert(0, S)


def run(code, home, **k): return subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {S!r})\n" + code], env={**os.environ, "ZEUXIS_HOME": str(home)}, stdout=subprocess.PIPE, text=True, **k)


def test_one_heavy_model_at_a_time_and_a_crash_lets_go(tmp_path):
    crash = run("import net, os\nwith net.heavy(): print('in', flush=True); os.kill(os.getpid(), 9)", tmp_path); assert crash.stdout.readline() == "in\n"; crash.wait()
    code = "import net, time\nwith net.heavy(): a = time.time(); time.sleep(.3); print(a, time.time())"; r = sorted([float(x) for x in p.communicate(timeout=20)[0].split()] for p in [run(code, tmp_path) for _ in range(4)])
    assert all(a[1] <= b[0] for a, b in zip(r, r[1:]))


def test_board_notes_from_four_sessions(tmp_path):
    [p.wait() for p in [run(f"import board; board.done('/x/p{i}', 'r', 'c', 'a | b', 't')", tmp_path) for i in range(4)]]; t = open(tmp_path / "designs.md").read(); assert t.count("# Designs") == 1 and all(f"| p{i} |" in t for i in range(4)) and "a / b" in t


def test_lessons_wait_for_a_yes(tmp_path):
    p = tmp_path / "one"; p.mkdir(); (p / "lessons.md").write_text("# L\n- Clouds go behind the rim.\n- Keep the lamp.\n"); home = tmp_path / "home"; c = [sys.executable, S + "/merge_lessons.py", str(p)]; env = {**os.environ, "ZEUXIS_HOME": str(home)}
    o = subprocess.run(c, env=env, capture_output=True, text=True).stdout; assert "2. Keep the lamp." in o and not (home / "lessons.md").exists()
    subprocess.run(c + ["--accept", "2"], env=env, check=True, capture_output=True); assert (home / "lessons.md").read_text().count("- ") == 1


def test_tidying_keeps_what_it_did_not_make(tmp_path):
    import comp; o = tmp_path / "out"; o.mkdir(); (tmp_path / "work").mkdir(); (tmp_path / "plan.json").write_text('{"approved_comp": "out/v1.png"}'); (o / "mine.pcraft").write_text("x")
    c = object.__new__(comp.Comp); c.p = str(tmp_path)
    for i in range(1, 7): [(o / f"v{i}{x}").write_text("x") for x in (".pcraft", ".psd", ".png")]; c.keep(f"v{i}")
    assert sorted(f.name for f in o.glob("*.pcraft")) == ["mine.pcraft", "v1.pcraft", "v4.pcraft", "v5.pcraft", "v6.pcraft"] and sorted(f.name for f in o.glob("*.psd")) == ["v1.psd", "v6.psd"] and len(list(o.glob("*.png"))) == 6
