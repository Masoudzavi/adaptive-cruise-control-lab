"""P3D: lessons, laboratories and the JavaScript numerics."""
import json
import pathlib
import re
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
LAYERS = ["intuition", "derivation", "implementation", "experiment", "insight", "check"]
DEMOS = {"geometry", "force", "aw", "sweep", "fair", "delay", "compare", "robust", "pid", "lqr", "observer", "gof"}


def _page(n):
    return (SITE / "lessons" / f"lesson-{n:02d}.html").read_text(encoding="utf8")


@pytest.mark.parametrize("n", range(1, 11))
def test_lesson_has_six_layers_exercises_and_solutions(n):
    t = _page(n)
    for layer in LAYERS:
        assert f'id="{layer}"' in t, (n, layer)
    assert t.count('class="exercise"') >= 4 and t.count('class="solution"') >= 4, n
    assert "katex" in t and 'class="katex-display"' in t, n          # equations were typeset at build time
    assert "??" not in t and "{{" not in t and "u_ceiling" not in t, n   # every generated value was substituted
    assert "$$" not in t, n                                           # no raw math left behind


def test_every_demo_named_in_a_lesson_exists_and_all_twelve_are_covered():
    used = set()
    for n in range(1, 11):
        used |= set(re.findall(r'data-demo="(\w+)"', _page(n)))
    assert used == DEMOS, DEMOS ^ used                               # all twelve demonstrations appear in lessons
    js = (SITE / "assets" / "js" / "lessonpage.js").read_text(encoding="utf8")
    for d in DEMOS:
        assert f"{d}:" in js, d                                      # a mount function exists
    assert len(DEMOS) == 12


def test_demo_data_files_have_the_fields_the_demos_read():
    L = json.loads((SITE / "data" / "lesson_data.json").read_text(encoding="utf8"))
    for k in ("with_aw", "without_aw"):
        r = L["anti_windup"]["runs"][k]
        assert {"t", "u", "u_req", "eta", "e", "iae", "time_at_limit_s"} <= set(r)
    assert L["anti_windup"]["runs"]["with_aw"]["time_at_limit_s"] < L["anti_windup"]["runs"]["without_aw"]["time_at_limit_s"]
    rows = L["lqr_sweep"]["rows"]
    assert len(rows) >= 6 and {"alpha_scale", "K", "poles", "iae", "rms_u", "min_bumper_gap_m", "peak_abs_e"} <= set(rows[0])
    M = json.loads((SITE / "data" / "model.json").read_text(encoding="utf8"))
    assert {"plant", "vehicle", "pid", "lqr", "observer"} <= set(M)


def test_private_sources_never_reach_the_site():
    gi = (ROOT / ".gitignore").read_text(encoding="utf8")
    assert "private_sources" in gi
    assert not any(p.suffix in (".docx", ".mlx") for p in SITE.rglob("*"))
    assert not (SITE / "private_sources").exists()


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_javascript_numerics_agree_with_python():
    r = subprocess.run(["node", str(ROOT / "tests" / "js" / "check_numeric.mjs")], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-500:]
    assert "FAIL" not in r.stdout and r.stdout.count("PASS") >= 40


def test_math_renderer_rejects_broken_tex():
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    r = subprocess.run(["node", str(ROOT / "scripts" / "p3d_math.mjs")], input=json.dumps([{"id": "x", "tex": r"\frac{1", "display": False}]),
                       capture_output=True, text=True, encoding="utf8")
    assert r.returncode != 0                                          # a typo must break the build, not print red text


@pytest.mark.skipif(shutil.which("node") is None or not __import__("os").environ.get("RUN_BROWSER_TESTS"), reason="set RUN_BROWSER_TESTS=1 (needs node and a Chromium-based browser)")
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_browser_interactions(scheme):
    r = subprocess.run(["node", str(ROOT / "tests" / "browser" / "check_interactions.mjs"), scheme], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout[-2500:]
