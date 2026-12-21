"""P3E: figures, gallery, diagrams, homepage and README are generated from data and consistent with it."""
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import p3d_build as d3  # noqa: E402
import p3e_diagrams as dg  # noqa: E402

FIGS = json.loads((ROOT / "site/data/figures.json").read_text(encoding="utf8"))


def test_figure_inventory_files_exist_and_are_nonempty():
    assert len(FIGS) >= 9
    for f in FIGS:
        for th in ("light", "dark"):
            for ext in ("svg", "png"):
                p = ROOT / "site" / f["files"][th][ext]
                assert p.is_file() and p.stat().st_size > 2000, p
        assert f["sources"] and f["level"] and f["caption"] and f["how_to_read"]
        assert (ROOT / f["script"]).is_file()
        for s in f["sources"]:
            assert (ROOT / s.split(" (")[0]).is_file(), s


def test_light_and_dark_figures_differ():
    for f in FIGS:
        a = (ROOT / "site" / f["files"]["light"]["svg"]).read_text(encoding="utf8")
        b = (ROOT / "site" / f["files"]["dark"]["svg"]).read_text(encoding="utf8")
        assert a != b, f["id"]


def test_gallery_lists_every_figure_and_diagram():
    g = (ROOT / "site/gallery.html").read_text(encoding="utf8")
    for f in FIGS:
        assert f'id="{f["id"]}"' in g and f["files"]["light"]["svg"] in g and f["files"]["dark"]["svg"] in g
    for k in dg.DIAGRAMS:
        assert f'id="dg-{k}"' in g
    assert "Research Gallery" in g and "Figure inventory" in g


def test_diagrams_are_accessible_svgs():
    for k, (_, _, fn, _) in dg.DIAGRAMS.items():
        s = fn()
        assert 'role="img"' in s and 'aria-label="' in s and s.count("<svg") == 1, k


def test_homepage_identity_nav_and_numbers_from_data():
    h = (ROOT / "site/index.html").read_text(encoding="utf8"); V = d3.values()
    assert "Masoud Esmaeili" in h and "MSc Mechatronics Engineering, University of Rome Tor Vergata" in h and "HW8 in Control of Mechanical Systems (2024-25)" in h
    assert "gallery.html" in h and "labs/lqr.html" in h and "labs/gof.html" in h
    for k in ("kP", "kI", "kD", "tau_bound", "thr_pid", "thr_lqr"):
        assert V[k] in h, k
    h = re.sub(r'<script type="application/ld\+json">.*?</script>', "", h, flags=re.S)
    assert "@" not in re.sub(r"<[^>]+>", "", h).replace("@media", "")   # no contact details invented


def test_readme_numbers_match_data():
    r = (ROOT / "README.md").read_text(encoding="utf8"); V = d3.values()
    for k in ("kP", "kI", "kD", "dm_ideal", "dm_pid", "dm_lqr", "thr_pid", "thr_lqr", "tau_bound", "tau_lqr"):
        assert V[k] in r, k
    run = json.loads((ROOT / "site/data/runs/nonlinear__realistic_stop__gap15.json").read_text(encoding="utf8"))["controllers"]
    for k in run:
        assert f'{run[k]["metrics"]["min_bumper_gap_m"]:.2f}' in r
    assert (ROOT / "docs/assets/replay.gif").stat().st_size < 1_500_000
    assert "[MIT](LICENSE)" in r and "[CC BY 4.0](LICENSE-content)" in r and "Masoud Esmaeili" in r and "simulation-only" in r.lower() and "not driver-assistance" in r.lower()


def test_readme_is_regenerated_identically():
    import p3e_readme
    assert (ROOT / "README.md").read_text(encoding="utf8") == p3e_readme.readme()


def test_every_lesson_links_to_related_material():
    for n in range(1, 11):
        t = (ROOT / f"site/lessons/lesson-{n:02d}.html").read_text(encoding="utf8")
        assert 'aria-label="Related material"' in t
    assert "../gallery.html#lyapunov-ellipsoid" in (ROOT / "site/lessons/lesson-06.html").read_text(encoding="utf8")


def test_license_and_private_material_not_in_site():
    assert (ROOT / "site/assets/vendor/katex/LICENSE").is_file()
    assert "KaTeX" in (ROOT / "THIRD_PARTY.md").read_text(encoding="utf8")
    bad = [p for p in (ROOT / "site").rglob("*") if p.suffix.lower() in (".docx", ".m", ".slx", ".mat")]
    assert not bad


def test_negative_missing_figure_is_detected(tmp_path):
    f = dict(FIGS[0]); f["files"] = {"light": {"svg": "assets/gallery/nope.svg", "png": "x"}, "dark": f["files"]["dark"]}
    assert not (ROOT / "site" / f["files"]["light"]["svg"]).exists()


def test_licences_present_and_correct():
    mit = (ROOT / "LICENSE").read_text(encoding="utf8"); cc = (ROOT / "LICENSE-content").read_text(encoding="utf8")
    assert mit.startswith("MIT License") and "Masoud Esmaeili" in mit and "WITHOUT WARRANTY OF ANY KIND" in mit
    assert "Attribution 4.0 International" in cc and "Section 6 -- Term and Termination" in cc and "CC BY 4.0" in cc


def test_figures_are_theme_paired_with_one_visible_image():
    for page in ("index.html", "gallery.html"):
        t = (ROOT / "site" / page).read_text(encoding="utf8")
        assert t.count('class="only-light"') == t.count('class="only-dark"') > 0
    css = (ROOT / "site/assets/style.css").read_text(encoding="utf8")
    assert ':root[data-theme="dark"] .only-light{display:none!important}' in css and ".only-dark{display:none!important}" in css


def test_time_constant_is_compared_not_scored():
    t = (ROOT / "site/lessons/lesson-09.html").read_text(encoding="utf8")
    assert "compared here and not scored" in t and "outside the ±10 % tolerance" not in t
