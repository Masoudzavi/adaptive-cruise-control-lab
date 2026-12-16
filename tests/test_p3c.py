"""P3C regression tests: terminal events, actuator consistency, fair metrics, independent verification. Each has a negative case."""
import json
import pathlib

import numpy as np
import pytest

from acc_lab import experiments as ex
from acc_lab import metrics as mt
from acc_lab import site_data as sd
from acc_lab import verification as v

ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def ctx():
    return ex.Context.load()


# ------------------------------------------------------------------ 4.1 terminal samples
@pytest.mark.parametrize("step", [1, 7, 20, 33])
def test_export_index_always_contains_terminal_sample(step):
    class R:  # minimal stand-in: only its length matters
        t = np.arange(4959) * 0.01
    idx = sd._export_index(R, step)
    assert idx[-1] == len(R.t) - 1 and idx[0] == 0 and np.all(np.diff(idx) > 0)


def test_plain_decimation_would_miss_the_terminal_sample():
    """Negative control: the old rule (every 20th sample) does not reach index 4958 -> this is the defect that was fixed."""
    n = 4959
    assert (n - 1) % 20 != 0 and np.arange(0, n, 20)[-1] != n - 1


@pytest.mark.parametrize("scale", [0.5, 0.35])
def test_collision_series_ends_at_event(ctx, scale):
    res, _ = sd.run_case(ctx, "nonlinear", "realistic_stop", "gap15", "pid_obs", brake_scale=scale, T_end=ctx.rb("horizon"))
    s = sd._series(res, 20)
    assert s["end"]["reason"] == "collision"
    assert s["t"][-1] == pytest.approx(res.collision_time, abs=1e-9) == pytest.approx(s["end"]["time_s"], abs=1e-9)
    assert s["bumper_gap"][-1] <= 0.0 and s["end"]["bumper_gap_m"] <= 0.0


def test_completed_run_ends_at_horizon_without_event(ctx):
    res, _ = sd.run_case(ctx, "nonlinear", "realistic_stop", "gap15", "lqr_obs", T_end=ctx.rb("horizon"))
    s = sd._series(res, 20)
    assert s["end"]["reason"] == "horizon" and res.collision_time is None and s["bumper_gap"][-1] > 0


# ------------------------------------------------------------------ 4.2 actuator consistency
def test_corrected_limit_equals_throttle_ceiling(ctx):
    lo, hi = ctx.u_lim
    assert hi == pytest.approx(1.0 - ctx.lin.u_ref) and hi < ctx.u_lim_source[1] and lo == ctx.u_lim_source[0]


def test_applied_increment_never_exceeds_ceiling(ctx):
    res, _ = sd.run_case(ctx, "nonlinear", "src_standard", "gap15", "lqr_obs")
    assert res.u.max() <= ctx.u_lim[1] + 1e-12 and res.u_unsat.max() > ctx.u_lim[1]   # the request does exceed it: the case is not vacuous


def test_total_command_never_above_one(ctx):
    res, _ = sd.run_case(ctx, "nonlinear", "src_standard", "gap15", "pid_obs")
    assert (ctx.lin.u_ref + res.u).max() <= 1.0 + 1e-12


def test_net_force_vs_brake_force_wording(ctx):
    chain = json.load(open(ROOT / "results" / "p3c_verification.json"))["actuator_chain"]
    assert chain["brake_actuator_force_at_min_command_N"] == pytest.approx(-5319.5, abs=0.1)
    assert chain["net_force_at_v_lin_and_min_command_N"] == pytest.approx(-5617.3, abs=0.1)
    assert "net" in sd.threshold_text({"pid_obs": {"tolerance": 5e-4, "collides_up_to": 0.5, "no_collision_from": 0.6},
                                       "lqr_obs": {"tolerance": 5e-4, "collides_up_to": 0.5, "no_collision_from": 0.6}}).lower()


# ------------------------------------------------------------------ 4.5 metrics
def test_rms_independent_of_duration():
    t1, t2 = np.linspace(0, 10, 1001), np.linspace(0, 40, 4001)
    assert mt.rms(t1, np.ones_like(t1) * 2) == pytest.approx(2.0) == pytest.approx(mt.rms(t2, np.ones_like(t2) * 2))
    assert mt.iae(t2, np.ones_like(t2)) > 3.9 * mt.iae(t1, np.ones_like(t1))      # IAE grows with duration: why it is not compared across horizons


def test_ttc_undefined_when_not_closing_or_overlapping():
    assert np.isnan(mt.min_ttc([10, 10], [5, 5], [5, 6])[0])            # follower slower or equal: never closing
    assert np.isnan(mt.min_ttc([-1, -2], [9, 9], [5, 5])[0])            # negative gap
    assert mt.min_ttc([10.0, 6.0], [7, 7], [5, 5])[0] == pytest.approx(3.0)


def test_standstill_error_nan_when_run_ends_early_or_moving():
    t = np.linspace(0, 3, 301)
    assert np.isnan(mt.standstill_error(t, np.zeros_like(t), np.zeros_like(t), 0.1))      # shorter than the window
    t = np.linspace(0, 20, 2001)
    assert np.isnan(mt.standstill_error(t, np.ones_like(t), np.ones_like(t), 0.1))        # still moving
    assert mt.standstill_error(t, np.full_like(t, -1.5), np.zeros_like(t), 0.1) == pytest.approx(-1.5)


def test_collision_metrics_flag_termination(ctx):
    _, m = sd.run_case(ctx, "nonlinear", "realistic_stop", "gap15", "pid_obs", brake_scale=0.5, T_end=ctx.rb("horizon"))
    assert m["termination_reason"] == "collision" and np.isnan(m["standstill_error_m"]) and m["duration_s"] < 70


# ------------------------------------------------------------------ 4.6 frequency and structure
def test_structure_checks(ctx):
    s = v.structure_checks(ctx)
    assert s["controllability_rank_augmented"] == 3 and s["observability_rank_observer"] == 2
    assert s["care_residual_relative_to_Q"] < 1e-10 and s["lyapunov_identity_residual"] < 1e-9 and s["K_equals_Rinv_BtP"]
    assert s["observer_poles_achieved"] == pytest.approx([-6.0, -2.0], abs=1e-9)


def test_frequency_checks_match_published_margins(ctx):
    f, pub = v.frequency_checks(ctx), json.load(open(ROOT / "results" / "margins.json"))
    for k, r in f.items():
        assert r["n_gain_crossovers"] == 1 and r["all_closed_loop_poles_stable"]
        assert r["S_plus_T_minus_1_max"] < 1e-12 and r["closed_loop_eigs_vs_control_max_diff"] < 1e-6  # repeated poles (-2 twice) are ill-conditioned: eps^(1/2) ~ 1e-8 per pole, observed ~8e-8
        assert r["delay_margin_s_min_over_crossovers"] == pytest.approx(pub[k]["delay_margin_s"], rel=1e-6)
        assert r["k_min_stability_boundary"] == pytest.approx(pub[k]["gain_margin"], rel=1e-4)


def test_frequency_check_detects_wrong_sign(ctx):
    """Negative control: with positive feedback (the as-coded error) the loop would not be stable at k = 1."""
    from acc_lab.verification import Ctl
    C = Ctl(ctx, pid=ctx.gains)
    assert np.all(C.closed_poles(1.0).real < 0) and not np.all(C.closed_poles(-1.0).real < 0)


# ------------------------------------------------------------------ 4.3 observer
def test_observer_error_derivation_reproduces_measured_bias(ctx):
    o = v.observer_error_analysis(ctx)
    assert o["standstill_bias_formula_mps"] == pytest.approx(3.7342, abs=1e-3)
    for w in o["windows"]:
        assert w["max_abs_error_from_delta_mps"] == pytest.approx(w["max_abs_measured_error_mps"], rel=0.02, abs=0.05)
    stand = [w for w in o["windows"] if w["t0"] == 60.0]
    assert all(w["max_abs_nonlinearity_and_command_mismatch_mps"] > 10 * w["max_abs_unknown_leader_acceleration_mps"] for w in stand)


# ------------------------------------------------------------------ 4.4 boundary
def test_boundary_independent_of_time_step(ctx):
    from acc_lab.site_data import run_case
    for c, expected in (("pid_obs", 0.5844), ("lqr_obs", 0.5582)):
        for dt in (0.02, 0.005):
            col = lambda k: run_case(ctx, "nonlinear", "realistic_stop", "gap15", c, brake_scale=k, T_end=ctx.rb("horizon"), dt=dt)[1]["collision"]  # noqa: E731
            assert col(expected - 1e-3) and not col(expected + 1e-3)
