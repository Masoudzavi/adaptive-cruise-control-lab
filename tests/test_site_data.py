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
