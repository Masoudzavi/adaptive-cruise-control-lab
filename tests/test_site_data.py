"""The site reads only generated data: check that data against results/ and the simulator, with negative cases."""
import csv
import json
import pathlib

import numpy as np
import pytest

from acc_lab import experiments as ex
from acc_lab.site_data import run_case

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "site" / "data"
needs = pytest.mark.skipif(not (DATA / "findings.json").exists(), reason="site data not generated")


@pytest.fixture(scope="module")
def ctx():
    return ex.Context.load()


def rows():
    return list(csv.DictReader(open(ROOT / "results" / "matrix_summary.csv", encoding="utf8")))


@needs
def test_lab_metrics_equal_results_matrix():
    for r in rows():
        run = json.loads((DATA / "runs" / f"{r['plant']}__{r['scenario']}__{r['gap']}.json").read_text(encoding="utf8"))
        m = run["controllers"][r["controller"]]["metrics"]
        assert m["min_bumper_gap_m"] == pytest.approx(float(r["min_bumper_gap_m"]), abs=1e-4, rel=1e-5)
        assert m["max_abs_e_m"] == pytest.approx(float(r["max_abs_e_m"]), abs=1e-4, rel=1e-5)
        assert m["collision"] == (r["collision"] == "True")


@needs
def test_exported_series_equal_the_results_timeseries_at_common_times():
    ts = {}
    for r in csv.DictReader(open(ROOT / "results" / "matrix_timeseries.csv", encoding="utf8")):
        if r["run_id"] == "nonlinear|realistic_stop|gap15|lqr_obs" and float(r["t"]) % 1.0 == 0.0:
            ts[float(r["t"])] = r
    run = json.loads((DATA / "runs" / "nonlinear__realistic_stop__gap15.json").read_text(encoding="utf8"))
    t, e = run["t"], run["controllers"]["lqr_obs"]["e"]
    checked = 0
    for i, ti in enumerate(t):
        if ti in ts:
            assert e[i] == pytest.approx(float(ts[ti]["e"]), abs=2e-4); checked += 1
    assert checked > 60


@needs
def test_geometry_bumper_gap_is_leader_minus_length_minus_follower():
    idx = json.loads((DATA / "runs" / "index.json").read_text(encoding="utf8"))
    L = idx["vehicle_length_m"]
    for rid in ("nonlinear__realistic_stop__gap15", "linear_full__src_standard__gap100", "nonlinear__q2_rolling__gap100"):
        run = json.loads((DATA / "runs" / f"{rid}.json").read_text(encoding="utf8"))
        for c in run["controllers"].values():
            d = np.array(run["leader"]["xA"]) - L - np.array(c["xB"]) - np.array(c["bumper_gap"])
            assert np.max(np.abs(d)) < 2e-3   # rounding of the exported positions only


@needs
def test_whatif_states_come_from_the_robustness_grids(ctx):
    W = json.loads((DATA / "whatif.json").read_text(encoding="utf8"))
    assert set(W["states"]["brake_scale"]) >= {1.0, *map(float, ctx.rb("brake_scale"))}
    assert W["states"]["loop_delay_s"] == [0.0, *map(float, ctx.rb("actuator_delay_s"))]
    agg = [r for r in csv.DictReader(open(ROOT / "results" / "robustness_aggregate.csv", encoding="utf8"))
           if r["category"] == "braking" and r["scenario"] == "realistic_stop" and r["gap"] == "gap15"]
    for v in (x for x in W["variants"] if x["param"] == "brake_scale" and x["value"] <= 0.5):
        for c, d in v["controllers"].items():     # severe braking loss collides, as in the robustness study
            assert d["metrics"]["collision"] is True
            assert any(int(a["collisions"]) > 0 and a["controller"] == c for a in agg)
    nominal = next(x for x in W["variants"] if x["param"] == "brake_scale" and x["value"] == 1.0)
    assert not any(d["metrics"]["collision"] for d in nominal["controllers"].values())   # negative case


@needs
def test_brake_threshold_brackets_the_collision_boundary(ctx):
    F = json.loads((DATA / "findings.json").read_text(encoding="utf8"))["brake_threshold"]["per_controller"]
    for c, b in F.items():
        lo = run_case(ctx, "nonlinear", "realistic_stop", "gap15", c, brake_scale=b["collides_up_to"], T_end=ctx.rb("horizon"))[1]
        hi = run_case(ctx, "nonlinear", "realistic_stop", "gap15", c, brake_scale=b["no_collision_from"], T_end=ctx.rb("horizon"))[1]
        assert lo["collision"] and not hi["collision"]
        assert b["no_collision_from"] - b["collides_up_to"] <= b["tolerance"] * 1.0001


@needs
def test_findings_equal_results_and_the_replay_reverses():
    F = json.loads((DATA / "findings.json").read_text(encoding="utf8"))
    pick = {r["controller"]: r for r in rows() if (r["plant"], r["scenario"], r["gap"]) == ("nonlinear", "realistic_stop", "gap15")}
    assert F["realistic_stop_pid_vs_lqr"]["pid_obs"]["min_bumper_gap_m"] == pytest.approx(float(pick["pid_obs"]["min_bumper_gap_m"]), rel=1e-6)
    f3 = F["reversing_leader_replay"]
    assert f3["leader_min_speed_mps"] == pytest.approx(-39.24, abs=5e-3) and f3["follower_min_speed_mps"] == pytest.approx(-40.07, abs=5e-3)


@needs
def test_site_contains_no_private_material():
    banned = ["private_sources"]
    priv = ROOT / "private_sources"
    if priv.exists():   # locally: also forbid the student ID, read from the private file names (never written into this repo)
        import re
        for f in priv.rglob("*"):
            banned += re.findall(r"\d{6,}", f.name)
    for p in (ROOT / "site").rglob("*"):
        if p.is_file():
            assert p.suffix.lower() not in {".mlx", ".docx", ".pdf", ".m"}, p
            text = p.read_text(encoding="utf8", errors="ignore")
            assert not any(b in text for b in banned), p


# ---------------------------------------------------------------- P3b pages: data consistency and builder checks
@needs
def test_frequency_margins_equal_results_margins():
    m = json.loads((ROOT / "results" / "margins.json").read_text(encoding="utf8"))
    f = json.loads((DATA / "frequency.json").read_text(encoding="utf8"))
    s = json.loads((DATA / "margins.json").read_text(encoding="utf8"))
    for c in ("pid_obs", "lqr_obs", "pid_ideal_rate"):
        assert s[c]["gain_margin"] == m[c]["gain_margin"] and 0 < m[c]["gain_margin"] < 1
        assert len(f["controllers"][c]["abs_S"]) == len(f["omega"])
        assert all(p["re"] < 0 for p in f["controllers"][c]["poles"])          # corrected loops are stable
    assert any(p["re"] > 0 for p in f["as_coded_poles"]["pid"])      # the original (wrong sign) loop is unstable: negative case for the check above


@needs
def test_loop_phase_branch_gives_the_reported_phase_margin():
    f = json.loads((DATA / "frequency.json").read_text(encoding="utf8"))
    m = json.loads((DATA / "margins.json").read_text(encoding="utf8"))
    for c in ("pid_obs", "lqr_obs", "pid_ideal_rate"):
        ph = f["controllers"][c]["L_phase_deg"]
        w = f["omega"]
        at_gc = float(np.interp(m[c]["w_gc"], w, ph))
        assert 180.0 + at_gc == pytest.approx(m[c]["phase_margin_deg"], abs=0.5)      # would fail on the wrong 360-degree branch


@needs
def test_robustness_rows_equal_aggregate_csv():
    agg = list(csv.DictReader(open(ROOT / "results" / "robustness_aggregate.csv", encoding="utf8")))
    rb = json.loads((DATA / "robustness.json").read_text(encoding="utf8"))
    assert len(rb) == len(agg)
    assert sum(r["collisions"] for r in rb) == sum(int(a["collisions"]) for a in agg)
    assert not any(r["collisions"] for r in rb if r["category"] in ("mass_scale", "Cd_scale", "gap_sigma_m", "sensor_delay_s", "actuator_delay_s") and r["scenario"] == "realistic_stop")


@needs
def test_replay_and_errata_data():
    R = json.loads((DATA / "replay.json").read_text(encoding="utf8"))
    assert min(R["as_written"]["vA"]) == pytest.approx(-39.24, abs=5e-3)
    assert min(R["intended"]["vA"]) > -0.5              # the intended profile never reverses the leader
    E = json.loads((DATA / "errata.json").read_text(encoding="utf8"))
    assert {e["id"] for e in E} >= {f"E{i}" for i in range(1, 14)}


@needs
def test_no_page_numbers_of_the_report_anywhere_on_the_site():
    import re
    for p in (ROOT / "site").rglob("*"):
        if p.suffix in {".html", ".json", ".js"}:
            assert not re.search(r"HW8 report p\.\s*\d", p.read_text(encoding="utf8", errors="ignore")), p


def test_export_refuses_a_dirty_tree(tmp_path, monkeypatch):
    from acc_lab import site_data
    monkeypatch.setattr(site_data, "_git_commit", lambda root: ("abc1234", True))
    monkeypatch.setattr(site_data, "_dirty_paths", lambda root: ["src/x.py"], raising=False)
    with pytest.raises(SystemExit):
        site_data.export_all(tmp_path)


def test_every_id_used_by_page_scripts_exists_in_its_page():
    import re
    pages = {"home.js": "index.html", "lab.js": "lab.html", "frequency.js": "frequency.html", "replay.js": "replay.html", "robustness.js": "robustness.html", "method.js": "method.html"}
    for js, page in pages.items():
        src = (ROOT / "site" / "assets" / "js" / js).read_text(encoding="utf8")
        html = (ROOT / "site" / page).read_text(encoding="utf8")
        used = set(re.findall(r'\$\("#([A-Za-z0-9_-]+)"\)', src)) | set(re.findall(r'getElementById\("([A-Za-z0-9_-]+)"\)', src))
        missing = [i for i in used if f'id="{i}"' not in html and f"id='{i}'" not in html]
        # ids created by the script itself are allowed
        created = [i for i in missing if f'id: "{i}"' in src or f'id="{i}"' in src or f"id: '{i}'" in src]
        assert [i for i in missing if i not in created] == [], (js, missing)


def test_lesson_scripts_run_and_print_something():
    import subprocess, sys
    for n in (1, 4, 10):
        r = subprocess.run([sys.executable, "-W", "ignore", str(ROOT / "lessons" / f"lesson_{n:02d}.py")], capture_output=True, text=True, cwd=ROOT)
        assert r.returncode == 0 and r.stdout.strip(), (n, r.stderr[-300:])
    # negative: lesson 4's anti-windup claim is only valid if the output shows a difference
    out = subprocess.run([sys.executable, "-W", "ignore", str(ROOT / "lessons" / "lesson_04.py")], capture_output=True, text=True, cwd=ROOT).stdout.splitlines()
    assert out[0] != out[1]
