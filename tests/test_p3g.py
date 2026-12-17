"""P3G review fixes: each test can fail (see the negative cases)."""
import fnmatch
import hashlib
import importlib.metadata as md
import json
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))


def tracked_text_files():
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True).stdout.splitlines()
    for n in out:
        p = ROOT / n
        if p.suffix.lower() in (".png", ".gif", ".woff2", ".pyc", ".svg") or not p.is_file():
            continue
        try:
            yield n, p.read_text(encoding="utf8")
        except UnicodeDecodeError:
            continue


# ------------------------------------------------------------------ 3. braking limit generated from G_L and m
def test_brake_limit_is_derived_from_gl_and_m_not_typed():
    from acc_lab import experiments as ex, site_data as sd
    from acc_lab.config import load_config
    ctx = ex.Context.load()
    derived = sd.brake_command_for_half_g(ctx)
    assert derived == pytest.approx(-(ctx.veh.g / 2) / (ctx.lin.G_L / ctx.veh.m), rel=1e-12)
    cfg = load_config("vehicle.yaml")["actuator"]["u_min_required_for_minus_g_over_2"]["value"]
    assert round(derived, 4) == cfg == -1.0478
    # negative case: the old hand-typed value would be caught
    assert round(derived, 4) != -1.0488


def test_brake_limit_text_in_errata_and_data_matches_the_derived_value():
    from acc_lab import experiments as ex, site_data as sd
    val = f"{sd.brake_command_for_half_g(ex.Context.load()):.4f}"
    for n in ("docs/ERRATA.md", "site/data/errata.json", "site/data/params.json", "configs/vehicle.yaml"):
        t = (ROOT / n).read_text(encoding="utf8")
        assert val in t and "1.0488" not in t, n


# ------------------------------------------------------------------ 4. gates at saved MATLAB precision
def test_matlab_reference_values_appear_at_printed_precision_only():
    for n, t in tracked_text_files():
        if n.startswith(("site/data/runs", "results/")) or n.endswith((".json",)):
            continue
        for lit in ("31.5579", "4.94574"):
            for line in t.splitlines():
                if lit in line:
                    assert "Python replay" in line or "python replay" in line.lower() or n.startswith("tests/") or n == "scripts/p1_gates.py" or "replay" in line.lower(), (n, line[:120])
    g = (ROOT / "docs/generated/p1_gates.md").read_text(encoding="utf8")
    assert "| 31.56 |" in g and "| 4.946 |" in g and "rounded to 2 dp" in g


# ------------------------------------------------------------------ 5, 6. wording
def test_no_public_mention_of_the_private_planning_artifact():
    for n, t in tracked_text_files():
        if n in ("CLAUDE.md", "tests/test_p3g.py"):
            continue
        assert not re.search(r"research kit", t, re.I), n


def test_private_material_sentence_is_accurate():
    for n in ("README.md", "LICENSE-content"):
        t = (ROOT / n).read_text(encoding="utf8")
        assert "never part of this repository" not in t and "never in the repo" not in t.lower(), n
        assert "not published" in t and "short quotation" in t.lower(), n


# ------------------------------------------------------------------ 1, 2. report wording
def test_bump_wording_and_quote_in_errata():
    e = (ROOT / "docs/ERRATA.md").read_text(encoding="utf8")
    assert "not strictly monotone" in e and "very small bump" in e and "exits saturation" in e and "| E15 |" in e
    for n in ("lessons_src/lesson_09.html", "scripts/p3e_readme.py"):
        t = (ROOT / n).read_text(encoding="utf8")
        assert "noted a small bump" in t and "opposite in sign" in t, n
    for n, t in tracked_text_files():
        if n.startswith(("docs/p3a", "CLAUDE.md", "tests/")):
            continue
        assert not re.search(r"claim that both controllers meet|did not mention|closing statement that both", t), n


def test_report_time_constant_definition_is_used_and_q2_measure_is_labelled():
    r = json.loads((ROOT / "results/p3c_verification.json").read_text(encoding="utf8"))["requirements"]
    for c in r["controllers"].values():
        assert c["t37_initial_excursion_s"] > 0 and abs(c["initial_excursion_check_e_at_0"] - 1.0) < 1e-9
    md_ = (ROOT / "docs/generated/hw8_requirements.md").read_text(encoding="utf8")
    assert "Q2 script measure (t63 from peak)" in md_ and "initial excursion" in md_


# ------------------------------------------------------------------ 8. one canonical bracket
def test_collision_bracket_is_one_consistent_source():
    f = json.loads((ROOT / "site/data/findings.json").read_text(encoding="utf8"))["brake_threshold"]["per_controller"]
    v = json.loads((ROOT / "results/p3c_verification.json").read_text(encoding="utf8"))["bisection"]["per_dt"]
    for dt, row in v.items():
        for c in f:
            assert row[c]["collides_up_to"] == f[c]["collides_up_to"] and row[c]["no_collision_from"] == f[c]["no_collision_from"], (dt, c)
    for c in f.values():
        assert 0 < c["no_collision_from"] - c["collides_up_to"] <= c["tolerance"]
    for n in ("site/assets/js/home.js",):
        t = (ROOT / n).read_text(encoding="utf8")
        assert "/ 2) * 100" not in t and "mid(" not in t


# ------------------------------------------------------------------ 9. regenerated, clean manifests
def test_manifests_come_from_a_clean_tree_and_current_configs():
    m = json.loads((ROOT / "results/manifest.json").read_text(encoding="utf8"))
    assert m["git_dirty"] is False
    for name, h in m["config_sha256"].items():
        assert hashlib.sha256((ROOT / "configs" / name).read_bytes()).hexdigest() == h, name
    s = json.loads((ROOT / "site/data/manifest.json").read_text(encoding="utf8"))
    assert s["git_dirty"] is False


def test_tests_json_total_equals_the_real_collection():
    cp = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"], cwd=ROOT, capture_output=True, text=True)
    real = sum(1 for l in cp.stdout.splitlines() if "::" in l)
    assert json.loads((ROOT / "site/data/tests.json").read_text(encoding="utf8"))["total"] == real


def test_summary_md_force_wording():
    s = (ROOT / "results/summary.md").read_text(encoding="utf8")
    assert "at the lowest command, -5617 N" not in s and "net at" in s and "actuator force" in s


# ------------------------------------------------------------------ 10. pinned dependencies
def test_dependencies_are_pinned_and_lock_matches_the_environment():
    lock = {}
    for line in (ROOT / "requirements.lock").read_text(encoding="utf8").splitlines():
        if line and not line.startswith("#"):
            name, ver = line.split(";")[0].split("==")
            lock[name.lower().replace("_", "-")] = ver.strip()
    assert {"numpy", "scipy", "control", "matplotlib", "pyyaml", "sympy", "pytest", "pillow"} <= set(lock)
    for name in ("numpy", "scipy", "control", "matplotlib", "pyyaml", "sympy", "pytest"):
        assert md.version(name) == lock[name], name
    py = (ROOT / "pyproject.toml").read_text(encoding="utf8")
    for dep in re.findall(r'"([A-Za-z0-9_.-]+)([<>=!~]=?[^"]*)?"', py[py.index("dependencies"):py.index("[tool")]):
        if dep[0].lower() in lock:
            assert dep[1].startswith("=="), dep
    ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf8")
    assert "-r requirements.lock" in ci and "--no-deps" in ci


# ------------------------------------------------------------------ 11. SVG byte reproducibility
def test_figures_are_byte_reproducible(tmp_path):
    import p3e_figures as fg
    saved = fg.OUT
    try:
        runs = []
        for k in range(2):
            d = tmp_path / str(k); d.mkdir(); fg.OUT = d
            fg.fig_requirements("light"); fg.fig_ellipsoid("dark"); fg.fig_gof("light")
            runs.append({f.name: f.read_bytes() for f in sorted(d.iterdir())})
        assert runs[0] == runs[1] and any(n.endswith(".svg") for n in runs[0])
        svg = next(v for n, v in runs[0].items() if n.endswith(".svg")).decode("utf8")
        assert "<dc:date>" not in svg
    finally:
        fg.OUT = saved


def test_committed_figures_equal_a_fresh_render(tmp_path):
    import p3e_figures as fg
    saved = fg.OUT
    try:
        fg.OUT = tmp_path; fg.fig_requirements("dark")
        for n in ("requirements-dark.svg", "requirements-dark.png"):
            assert (tmp_path / n).read_bytes() == (ROOT / "site/assets/gallery" / n).read_bytes(), n
    finally:
        fg.OUT = saved


# ------------------------------------------------------------------ 12. THIRD_PARTY covers every vendored file
def test_every_vendored_file_is_listed_in_third_party():
    tp = (ROOT / "THIRD_PARTY.md").read_text(encoding="utf8")
    patterns = re.findall(r"`([^`]+)`", tp)
    files = [p.relative_to(ROOT).as_posix() for base in ("site/assets/vendor", "tools/vendor") for p in (ROOT / base).rglob("*") if p.is_file()]
    assert files
    for f in files:
        assert any(fnmatch.fnmatch(f, pat) or f == pat for pat in patterns), f"{f} is not listed in THIRD_PARTY.md"
    assert "Pillow" in tp and "OFL" in tp and "0.16.11" in tp
    assert (ROOT / "site/assets/vendor/katex/fonts/OFL-1.1.txt").is_file()


def test_third_party_check_can_fail():
    patterns = ["site/assets/vendor/katex/katex.min.css"]
    assert not any(fnmatch.fnmatch("site/assets/vendor/other/thing.js", p) for p in patterns)


# ------------------------------------------------------------------ 13. README structure
def test_readme_headings_and_contribution_placeholder():
    r = (ROOT / "README.md").read_text(encoding="utf8")
    for line in r.splitlines():
        assert not re.search(r"\S\s+## ", line), f"heading glued to text: {line[:80]}"
    for h in ("## Licence", "## Contribution", "## Provenance"):
        assert re.search(rf"^{re.escape(h)}\s*$", r, re.M), h
    sec = r[r.index("## Contribution"):r.index("## Licence")]
    assert "to be written by the author" in sec.lower() and len(re.sub(r"<!--.*?-->|_[^_]*_", "", sec, flags=re.S).split()) < 6
    assert "pending" not in r.lower()


# ------------------------------------------------------------------ 14. lesson references to errata
ERRATA_KEYWORDS = {"E1": ("mask", "overlap"), "E2": ("reduced", "drops", "dropped", "term"), "E3": ("header", "comment", "script", "line"), "E4": ("sign", "positive feedback", "feedback"),
                   "E5": ("sign", "feedback", "integrator", "plant"), "E6": ("gap", "15", "100"), "E7": ("clamp", "speed"), "E9": ("equal", "real", "pole"),
                   "E10": ("weight", "alpha", "q_base", "q"), "E11": ("observer", "a_a", "leader", "assum"), "E13": ("rolling", "traffic", "unrealistic", "stop"), "E14": ("brake", "torque", "wheel")}


def _matches(i, sentence, row):
    return any(w in sentence.lower() and w in row.lower() for w in ERRATA_KEYWORDS[i])


def test_lesson_errata_references_match_the_errata_content():
    errata = {e["id"]: e for e in json.loads((ROOT / "site/data/errata.json").read_text(encoding="utf8"))}
    from lessons_content import LESSONS
    for les in LESSONS:
        assert les["errata"] in errata, les
    n_checked = 0
    for p in sorted((ROOT / "lessons_src").glob("lesson_*.html")):
        t = p.read_text(encoding="utf8")
        for m in re.finditer(r"errata\s+(E\d+)((?:\s*,\s*E\d+|\s+and\s+E\d+)*)", t):
            ids = [m.group(1)] + re.findall(r"E\d+", m.group(2))
            sentence = t[max(0, m.start() - 260): m.end() + 60]
            for i in ids:
                assert i in errata and i in ERRATA_KEYWORDS, (p.name, i)
                assert _matches(i, sentence, errata[i]["finding"] + " " + errata[i]["where"]), f"{p.name}: the sentence cites {i} but does not match its content"
                n_checked += 1
    assert n_checked >= 5


def test_lesson_errata_check_can_fail():
    row = "HW8 MATLAB, PID script:5 vs :63. The header comment of the MATLAB script (not the report text) gives kD = ..."
    wrong = "the formulas printed in the report text have the pieces in a different order, which is errata E3"
    right = "the comment in the header of the MATLAB script (line 5) has the pieces in a different order from the code (line 63), which is errata E3"
    assert not _matches("E3", wrong, row)
    assert _matches("E3", right, row)


# ------------------------------------------------------------------ 16, 17
def test_navigation_is_short_and_reference_hub_lists_the_rest():
    h = (ROOT / "site/index.html").read_text(encoding="utf8")
    nav = h[h.index('<nav aria-label="Main">'):h.index("</nav>")]
    assert nav.count("<a ") <= 5 and "reference.html" in nav
    ref = (ROOT / "site/reference.html").read_text(encoding="utf8")
    for t in ("lab.html", "replay.html", "method.html", "frequency.html", "robustness.html"):
        assert t in ref
    assert "HW8</strong> is the course homework" in h and "Level 1, 2 and 3" in h


def test_no_stale_comments_or_page_numbers():
    assert "QUESTION" not in (ROOT / "configs/scenarios.yaml").read_text(encoding="utf8")
    assert "Not yet run on GitHub" not in (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf8")
    for n in ("docs/ERRATA.md", "configs/vehicle.yaml", "configs/controllers.yaml", "configs/scenarios.yaml"):
        assert not re.search(r"\b[Pp]\.\s?\d+\b|\bpage \d+", (ROOT / n).read_text(encoding="utf8")), n


def test_pid_lab_leader_acceleration_slider_reaches_both_interval_ends():
    js = (ROOT / "site/assets/js/labs/pid.js").read_text(encoding="utf8")
    assert "step: (g0 / 3 + g0 / 2) / 500" in js and "step: 0.05, value: st.a" not in js
