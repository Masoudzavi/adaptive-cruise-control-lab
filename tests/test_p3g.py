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
    t = (ROOT / "lessons_src/lesson_09.html").read_text(encoding="utf8")
    assert "noted a small bump" in t and "opposite in sign" in t
    r = (ROOT / "README.md").read_text(encoding="utf8")
    assert "noted a small bump" in r and "opposite-sign excursion" in r
    for n, t in tracked_text_files():
        if n.startswith(("docs/p3a", "CLAUDE.md", "tests/")):
            continue
        assert not re.search(r"claim that both controllers meet|did not mention|closing statement that both", t), n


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
        assert hashlib.sha256((ROOT / "configs" / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == h, name     # line endings differ between checkouts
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
    lock_name = "requirements.lock" if sys.version_info >= (3, 12) else "requirements-py311.lock"
    lock = {}
    for line in (ROOT / lock_name).read_text(encoding="utf8").splitlines():
        if line and not line.startswith("#"):
            name, ver = line.split(";")[0].split("==")
            lock[name.lower().replace("_", "-")] = ver.strip()
    assert {"numpy", "scipy", "control", "matplotlib", "pyyaml", "sympy", "pytest", "pillow"} <= set(lock)
    for name in ("numpy", "scipy", "control", "matplotlib", "pyyaml", "sympy", "pytest"):
        assert md.version(name) == lock[name], (name, lock_name)
    py = (ROOT / "pyproject.toml").read_text(encoding="utf8")
    for dep in re.findall(r'"([A-Za-z0-9_.-]+)([<>=!~]=?[^";]*)?(?:;[^"]*)?"', py[py.index("dependencies"):py.index("[tool")]):
        if dep[0].lower() in lock:
            assert dep[1].startswith("=="), dep
    assert "numpy==2.5.5" in py and "numpy==2.4.6" in py
    ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf8")
    assert "requirements-py311.lock" in ci and "requirements.lock" in ci and "--no-deps" in ci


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
        # SVG text is byte-identical across platforms; PNG rasterisation depends on the platform's FreeType build, so PNGs are only compared run to run
        assert (tmp_path / "requirements-dark.svg").read_bytes() == (ROOT / "site/assets/gallery/requirements-dark.svg").read_bytes()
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
def test_readme_headings_are_well_formed_and_in_the_planned_order():
    r = (ROOT / "README.md").read_text(encoding="utf8")
    for line in r.splitlines():
        assert not re.search(r"\S\s+## ", line), f"heading glued to text: {line[:80]}"
    heads = re.findall(r"^## (.+)$", r, re.M)
    want = ["The engineering problem", "Explore the interactive lab", "What the experiments reveal", "From physics to feedback", "Four interactive laboratories",
            "The learning path", "Research Gallery", "Replay preview", "Under the hood", "Reproduce the results", "What the model does not capture", "Behind the project",
            "References and development notes", "Licence"]
    facts_n = __import__("facts").counts()["labs"]; want[4] = f"{facts_n} interactive laboratories"
    assert heads == want, heads
    assert "pending" not in r.lower() and "to be written" not in r.lower()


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
    assert "HW8</strong> is my master's-level control engineering project" in h and "<strong>Level 1</strong>, historical reproduction" in h and "<strong>Level 3</strong>, nonlinear extension" in h


def test_no_stale_comments_or_page_numbers():
    assert "QUESTION" not in (ROOT / "configs/scenarios.yaml").read_text(encoding="utf8")
    assert "Not yet run on GitHub" not in (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf8")
    for n in ("docs/ERRATA.md", "configs/vehicle.yaml", "configs/controllers.yaml", "configs/scenarios.yaml"):
        assert not re.search(r"\b[Pp]\.\s?\d+\b|\bpage \d+", (ROOT / n).read_text(encoding="utf8")), n


def test_pid_lab_leader_acceleration_slider_reaches_both_interval_ends():
    js = (ROOT / "site/assets/js/labs/pid.js").read_text(encoding="utf8")
    assert "step: (g0 / 3 + g0 / 2) / 500" in js and "step: 0.05, value: st.a" not in js


# ------------------------------------------------------------------ P3H: complete-response shape analysis (positive and negative cases)
def _shape(e):
    import numpy as np
    from acc_lab import verification as v
    t = np.linspace(0, 20, 20001)
    return v.response_shape(t, e(t))


def test_shape_monotone_response_has_no_reversal_no_rebound():
    import numpy as np
    r = _shape(lambda t: np.exp(-t) * (1 - np.exp(-5 * t)))
    assert r == {"opposite_excursion_fraction": 0.0, "same_sign_rebound_fraction": 0.0, "sign_reversals": 0, "oscillatory": False}


def test_shape_detects_overshoot_and_oscillation():
    import numpy as np
    r = _shape(lambda t: np.exp(-0.3 * t) * np.sin(t))
    assert r["opposite_excursion_fraction"] > 0.3 and r["sign_reversals"] >= 2 and r["oscillatory"]


def test_shape_detects_a_reversal_BEFORE_the_peak_that_an_after_peak_check_misses():
    import numpy as np
    pre = lambda t: np.where(t < 1, -0.05 * np.sin(np.pi * t), 0.0) + np.where(t >= 1, np.exp(-(t - 1) / 3) * (1 - np.exp(-(t - 1) * 3)), 0.0)  # noqa: E731
    t = np.linspace(0, 20, 20001); e = pre(t); k = int(np.argmax(np.abs(e)))
    after_peak_only = max(0.0, float(np.max(-np.sign(e[k]) * e[k:])) / abs(e[k]))
    assert after_peak_only == 0.0                                    # the previous implementation would have called this "met"
    r = _shape(pre)
    assert r["opposite_excursion_fraction"] == pytest.approx(0.05 / float(np.max(np.abs(e))), rel=0.01) and r["sign_reversals"] == 1 and not r["oscillatory"]


def test_shape_separates_a_same_sign_bump_from_a_sign_reversal():
    import numpy as np
    r = _shape(lambda t: np.exp(-t / 4) * (1 - np.exp(-3 * t)) + 0.05 * np.exp(-(t - 8) ** 2))
    assert r["opposite_excursion_fraction"] == 0.0 and r["sign_reversals"] == 0 and r["same_sign_rebound_fraction"] > 5e-4


def test_shape_ignores_numerical_zeros():
    import numpy as np
    r = _shape(lambda t: np.exp(-t) * (1 - np.exp(-5 * t)) - 1e-9)
    assert r["opposite_excursion_fraction"] == 0.0 and r["sign_reversals"] == 0


def test_generated_requirements_use_the_complete_response_and_the_q2_measure():
    r = json.loads((ROOT / "results/p3c_verification.json").read_text(encoding="utf8"))["requirements"]["controllers"]
    assert all("t37_initial_excursion_s" not in c and "R2b_report_definition" not in c for c in r.values())
    assert r["pid_ideal_rate"]["a_minus_g_over_2"]["R1_no_overshoot"] == "met" and r["lqr_obs"]["a_minus_g_over_2"]["R1_no_overshoot"] == "not met"
    for c in r.values():
        assert c["tau_modal_s"] == c["slowest_pole_time_constant_s"] > 0 and c["a_minus_g_over_2"]["t63_after_peak_s"] != pytest.approx(c["tau_modal_s"], abs=0.2)
    t = (ROOT / "docs/generated/hw8_requirements.md").read_text(encoding="utf8")
    assert "not mathematically identical" in t and "initial excursion" not in t


# ------------------------------------------------------------------ P3H
def _node():
    import shutil
    n = shutil.which("node")
    assert n, "Node.js is required (see .nvmrc); the JavaScript numerical checks must not be skipped silently"
    return n


def test_node_version_matches_nvmrc_major():
    want = (ROOT / ".nvmrc").read_text(encoding="utf8").strip().lstrip("v").split(".")[0]
    got = subprocess.run([_node(), "--version"], capture_output=True, text=True).stdout.strip().lstrip("v").split(".")[0]
    assert int(got) >= int(want), (got, want)


def test_javascript_numerics_run_and_pass_with_a_real_check_count():
    r = subprocess.run([_node(), "tests/js/check_numeric.mjs"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0 and "all passed" in r.stdout, r.stdout[-400:] + r.stderr[-400:]
    assert r.stdout.count("PASS") >= 40 and "FAIL" not in r.stdout


def test_version_is_consistent_for_the_release_candidate():
    py = (ROOT / "pyproject.toml").read_text(encoding="utf8")
    assert re.search(r'^version = "1\.0\.0"', py, re.M)


def test_readme_opening_and_behind_the_project_are_exact():
    r = (ROOT / "README.md").read_text(encoding="utf8")
    assert r.startswith("# Adaptive Cruise Control Lab\n\n**How do you control a vehicle when you don't know what the driver ahead will do next?**\n\n")
    assert "An interactive exploration of vehicle dynamics, feedback control, optimal control and state estimation — from Newton's laws to Riccati equations.\n\nDerive the mathematics. Experiment with the controllers. Explore their limitations.\n\nBuilt for engineers who want to understand not just whether a control system works, but why." in r
    behind = ("## Behind the project\n\nThis project started during my MSc in Mechatronics Engineering at the University of Rome Tor Vergata, with a deceptively simple problem: keeping two moving vehicles at a constant distance.\n\n"
              "What interested me most was the mathematics behind it — how poles shape motion, how observers recover missing information, and how optimal control balances performance against physical constraints.\n\n"
              "I revisited my original MATLAB study to investigate its assumptions, challenge its results and turn it into the kind of interactive control-engineering resource I would have loved to have as a student.\n\n"
              "— **Masoud Esmaeili** | Mechatronics & Robotics Engineer\n")
    assert behind in r
    assert "docs/DEVELOPMENT.md" in r and (ROOT / "docs/DEVELOPMENT.md").is_file()
    d = (ROOT / "docs/DEVELOPMENT.md").read_text(encoding="utf8")
    assert "The original academic study and engineering direction are by Masoud Esmaeili. AI-assisted development tools were used during the software reconstruction, testing and documentation." in d
    import p3e_readme
    assert r == p3e_readme.readme()


def test_public_pages_carry_no_ai_branding_and_the_new_identity():
    for n in ("site/index.html", "site/gallery.html", "site/method.html", "site/reference.html", "README.md"):
        t = (ROOT / n).read_text(encoding="utf8")
        assert not re.search(r"Claude|Generated with|Co-Authored|written by Claude|AI assistance", t), n
    h = (ROOT / "site/index.html").read_text(encoding="utf8")
    assert "Mechatronics &amp; Robotics Engineer" in h and "github.com/Masoudzavi/adaptive-cruise-control-lab" in h
    assert "How do you control a vehicle when you don't know what the driver ahead will do next?" in h


def test_gallery_cards_have_configuration_units_limitations_and_data():
    g = (ROOT / "site/gallery.html").read_text(encoding="utf8")
    for f in json.loads((ROOT / "site/data/figures.json").read_text(encoding="utf8")):
        assert f["configuration"] and f["units"] and f["limitations"] and f["script"]
    assert g.count("<strong>Configuration.</strong>") == g.count("<strong>Limitations.</strong>") == g.count("<strong>Units.</strong>") >= 9
    assert 'href="data/model.json" download' in g and 'href="data/p3c_verification.json" download' in g
    assert (ROOT / "site/data/p3c_verification.json").is_file()


P3H_BASE = "d4aa16b"   # last commit before the attribution policy changed; earlier history is not rewritten


def test_no_commit_after_the_policy_change_carries_an_ai_coauthor_trailer():
    r = subprocess.run(["git", "-C", str(ROOT), "log", "--format=%B%x01", f"{P3H_BASE}..HEAD"], capture_output=True, text=True)
    if r.returncode != 0:
        pytest.skip("history before the policy change is not available in this checkout")
    for body in r.stdout.split("\x01"):
        assert "Co-Authored-By" not in body and "Generated with" not in body, body[:80]


def test_trailer_check_can_fail():
    assert "Co-Authored-By" in "fix\n\nCo-Authored-By: Someone <a@b.invalid>"


def test_privacy_audit_of_tracked_files():
    docs, personal = [], re.compile(r"[A-Za-z]:\\Users\\|/Users/[a-z]|OneDrive|@gmail\.|@hotmail\.|@outlook\.|@yahoo\.|BEGIN (RSA|OPENSSH|PRIVATE)|ghp_[A-Za-z0-9]{20}|api[_-]?key\s*[:=]", re.I)
    files = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True).stdout.splitlines()
    for n in files:
        assert not n.lower().endswith((".docx", ".doc", ".pdf", ".mlx", ".slx", ".mat", ".pptx", ".xlsx")), f"private document type tracked: {n}"
        assert not n.startswith("private_sources/"), n
    for n, t in tracked_text_files():
        if n in ("CLAUDE.md", "tests/test_p3g.py"):      # the second one contains the patterns themselves
            continue
        assert not personal.search(t), f"personal path, address or credential pattern in {n}"
    assert "private_sources/" in (ROOT / ".gitignore").read_text(encoding="utf8")


def test_privacy_audit_can_fail():
    rx = re.compile(r"[A-Za-z]:\\Users\\|OneDrive|@gmail\.", re.I)
    assert rx.search("C:\\Users\\someone\\file") and rx.search("a@gmail.com") and not rx.search("site/data/model.json")


def test_image_metadata_has_no_local_paths():
    from PIL import Image
    for n in subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True).stdout.splitlines():
        if n.lower().endswith((".png", ".gif")):
            with Image.open(ROOT / n) as im:
                blob = " ".join(str(v) for v in im.info.values())
            assert not re.search(r"Users|OneDrive|masou|C:\\\\", blob), n


def test_readme_hero_is_a_sharp_static_image_with_the_live_links():
    import struct
    r = (ROOT / "README.md").read_text(encoding="utf8")
    first_screen = r[: r.index("## The engineering problem")]
    assert 'docs/assets/hero.png' in first_screen and "replay.gif" not in first_screen
    assert "For the full interactive replay and laboratories, " in first_screen and "open the live site" in first_screen
    for needle in ("Live laboratory", "Research gallery", "Release v1.0.0"):
        assert needle in first_screen
    assert "## Replay preview" in r and r.index("replay.gif") > r.index("## Replay preview")
    png = (ROOT / "docs/assets/hero.png").read_bytes()
    w, h = struct.unpack(">II", png[16:24])
    assert w >= 2000 and h > 1000        # twice the CSS pixel density: crisp when GitHub scales it to the README column
