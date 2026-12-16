import json
import pathlib

import control as ct
import numpy as np
import pytest

from acc_lab import analysis as an
from acc_lab import experiments as ex
from acc_lab import scenarios as S
from acc_lab.controllers import LQRObserverController, PIDController
from acc_lab.observer import Observer
from acc_lab.scenarios import Scenario
from acc_lab.simulate import Plant, simulate

ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def ctx():
    return ex.Context.load()


class Spy:
    """Controller stub: records what it is given, outputs a fixed script of commands."""
    u_unsat, saturated, eta = 0.0, False, 0.0

    def __init__(self, cmd=lambda k: 0.0):
        self.cmd, self.k, self.seen = cmd, 0, []

    def reset(self):
        self.k, self.seen = 0, []

    def update(self, dt, e, edot=None):
        self.seen.append(e)
        u = self.cmd(self.k)
        self.k += 1
        return u


def _ramp_scn():
    return Scenario("ramp", lambda t, v: 1.0, 10.0, 10.0, True, 100.0)


# ---------------------------------------------------------------- matched design
def test_matched_controllers_share_limits_observer_and_step(ctx):
    a, b = ex.make_controller("pid_obs", ctx), ex.make_controller("lqr_obs", ctx)
    assert (a.u_min, a.u_max) == (b.u_min, b.u_max) == ctx.u_lim
    # P3C (4.2): the upper limit is the actuator ceiling 1 - u_ref, the source's -1.2 / 1.0 stay available as u_lim_source
    assert ctx.u_lim_source == (-1.2, 1.0) and ctx.u_lim == pytest.approx((-1.2, 1.0 - ctx.lin.u_ref))
    assert np.allclose(a.observer.L, b.observer.L)
    assert np.allclose(a.observer.Ao, b.observer.Ao) and np.allclose(a.observer.Bo, b.observer.Bo)
    # the study uses one plant factory and one step size for everything
    assert ctx.m("dt") == 0.01


def test_all_matrix_jobs_cover_every_combination(ctx):
    jobs = ex.matrix_jobs(ctx)
    assert len(jobs) == 2 * 7 * 2 * 3 and len({tuple(j.values()) for j in jobs}) == len(jobs)


def test_pid_with_observer_loop_obeys_separation(ctx):
    P = an.plant_tf(ctx.lin.F_L, ctx.lin.G_L, ctx.veh.m)
    C = an.pid_observer_controller(ctx.gains, ctx.lin.F_L, ctx.lin.G_L, ctx.veh.m, ctx.obs_poles)
    got = np.sort_complex(an.closed_loop_poles(P, C))
    want = np.sort_complex(np.concatenate([ctx.gains.closed_loop_poles(ctx.lin, ctx.veh.m), [-2.0, -6.0]]))
    assert got == pytest.approx(want, abs=1e-6)


# ---------------------------------------------------------------- brake and geometry configuration
def test_brake_force_limit_matches_the_nonlinear_force_at_the_lowest_command(ctx):
    veh, lin = ctx.veh, ctx.lin
    limit = ctx.veh_cfg["actuator"]["brake_force_limit"]["value"]
    assert limit == pytest.approx(-1.2 * lin.G_L, abs=5e-3)
    net = veh.force(veh.v_lin, lin.u_ref + ctx.u_lim[0], ctx.brake_gain_default)
    assert net == pytest.approx(limit, abs=5e-3)          # the cap is exactly the net force at u = -1.2 at 20 m/s


def test_insufficient_braking_case_is_the_report_force(ctx):
    case = [c for c in ex.robustness_cases(ctx) if c["param"].startswith("report_760")][0]
    veh, lin = ctx.veh, ctx.lin
    brake_only = case["kw"]["brake_scale"] * ctx.brake_gain_default * (lin.u_ref + ctx.u_lim[0])
    assert brake_only == pytest.approx(-760.0 / 0.32, abs=1e-6)   # brake force excluding resistance


# ---------------------------------------------------------------- scenarios
def test_realistic_scenarios_follow_the_stated_kinematics(ctx, veh, lin):
    for kind, vend in (("rolling", 20.0), ("stop", 0.0)):
        scn = S.realistic(kind)
        r = simulate(Plant("linear_full", veh, lin), Spy(), scn, 100.0, 0.01)
        at = lambda t: r.vA[int(round(t / 0.01))]  # noqa: E731
        assert at(5.0) == pytest.approx(20.0, abs=1e-9) and at(15.0) == pytest.approx(30.0, abs=1e-9)
        assert at(45.0) == pytest.approx(30.0, abs=1e-9) and at(55.0) == pytest.approx(vend, abs=1e-9)
        assert r.vA.max() == pytest.approx(30.0, abs=1e-9) and r.vA.min() >= 0.0


def test_corrected_study_leader_never_reverses(ctx, veh, lin):
    for scn in ex.matrix_scenarios(ctx).values():
        r = simulate(Plant("linear_full", veh, lin), Spy(), scn[0], 100.0, 0.01)
        assert r.vA.min() >= 0.0, scn[0].name


# ---------------------------------------------------------------- noise, delay, flags
def test_noise_is_seeded_and_zero_sigma_is_exact(ctx, veh, lin):
    def run(**kw):
        spy = Spy()
        simulate(Plant("linear_full", veh, lin), spy, _ramp_scn(), 100.0, 0.01, **kw)
        return np.array(spy.seen)
    base = run()
    assert np.array_equal(run(sensor_sigma=0.0, seed=7), base)
    a, b, c = run(sensor_sigma=0.1, seed=1), run(sensor_sigma=0.1, seed=1), run(sensor_sigma=0.1, seed=2)
    assert np.array_equal(a, b) and not np.array_equal(a, c)
    assert np.std(a - base) == pytest.approx(0.1, rel=0.1)


def test_sensor_delay_shifts_the_measurement(ctx, veh, lin):
    ref, dly = Spy(), Spy()
    simulate(Plant("linear_full", veh, lin), ref, _ramp_scn(), 100.0, 0.01)
    simulate(Plant("linear_full", veh, lin), dly, _ramp_scn(), 100.0, 0.01, sensor_delay=0.25)
    r, d = np.array(ref.seen), np.array(dly.seen)
    assert np.allclose(d[25:], r[:-25]) and np.allclose(d[:25], 0.0)
    assert np.max(np.abs(r)) > 1.0          # the signal really moves, so the shift is observable


def test_actuator_delay_shifts_the_applied_input(ctx, veh, lin):
    spy = Spy(cmd=lambda k: 0.5 if k >= 100 else 0.0)
    r = simulate(Plant("linear_full", veh, lin), spy, _ramp_scn(), 100.0, 0.01, actuator_delay=0.3)
    first = int(np.argmax(r.u > 0)) - 1           # log index k+1 holds the input applied during step k
    assert first == 100 + 30


def test_close_gap_flag_is_separate_from_collision(ctx, veh, lin):
    def run(gap):
        p = Plant("linear_full", veh, lin, vehicle_length=4.5, min_gap=2.0)
        return simulate(p, Spy(), Scenario("still", lambda t, v: 0.0, 0.0, 2.0, True, gap), gap, 0.01)
    far, close, crash = run(10.0), run(4.5 + 1.0), run(4.5 - 0.5)
    assert far.collision_time is None and far.close_time is None
    assert close.collision_time is None and close.close_time is not None
    assert crash.collision_time is not None


# ---------------------------------------------------------------- delay margin from the analysis vs the simulation
def _pulse():
    return Scenario("pulse", lambda t, v: 1.0 if 1.0 <= t < 2.0 else 0.0, 20.0, 200.0, True, 100.0)


def _loop_gain_ratio_decay(ctx, name, delay):
    ctrl = ex.make_controller(name, ctx)
    ctrl.u_min, ctrl.u_max = -1e9, 1e9                      # linear regime: no saturation, so the margin applies
    r = simulate(Plant("linear_full", ctx.veh, ctx.lin), ctrl, _pulse(), 100.0, 0.01, actuator_delay=delay)
    peak = np.max(np.abs(r.e[: int(8 / 0.01)]))    # response to the pulse, before any instability can dominate
    tail = np.max(np.abs(r.e[-int(20 / 0.01):]))
    return tail / peak


@pytest.mark.parametrize("name", ["pid_radar", "lqr_obs", "pid_obs"])
def test_delay_margin_predicts_stability_in_simulation(ctx, name):
    key = {"pid_radar": "pid_ideal_rate"}.get(name, name)
    _, margins = ex.gang_of_four(ctx)
    dm = margins[key]["delay_margin_s"]
    assert 0.3 < dm < 1.0
    assert _loop_gain_ratio_decay(ctx, name, 0.0) < 1e-3                 # nominal: decays
    assert _loop_gain_ratio_decay(ctx, name, 0.8 * dm) < 1e-2            # below the margin: still decays
    assert _loop_gain_ratio_decay(ctx, name, 1.3 * dm) > 1.0             # beyond the margin: does not decay (limit cycle bounded only by the no-reverse clamp)


# ---------------------------------------------------------------- determinism and cross-consistency
def test_nominal_robustness_row_equals_the_matrix_row(ctx):
    job = {"plant": "nonlinear", "scenario": "realistic_stop", "gap": "gap15", "controller": "pid_obs"}
    row, _ = ex.run_matrix_case(job)
    case = [c for c in ex.robustness_cases(ctx) if c["category"] == "nominal"][0]
    rob = ex.run_robustness_case({"case": case, "scenario": "realistic_stop", "gap": "gap15", "controller": "pid_obs"})
    for k in ("iae_m_s", "max_abs_e_m", "min_bumper_gap_m", "peak_abs_u", "collision"):
        assert rob[k] == row[k], k
    again = ex.run_matrix_case(job)[0]
    assert repr(again) == repr(row)    # deterministic (repr: NaN fields compare equal)


def test_weaker_brakes_never_improve_the_minimum_gap(ctx):
    scn, _ = ex.matrix_scenarios(ctx)["realistic_stop"]
    out = []
    for scale in (1.0, 0.5, 0.35):
        plant = ex.make_plant("nonlinear", ctx, brake_gain=ctx.brake_gain_default * scale)
        r = simulate(plant, ex.make_controller("lqr_obs", ctx), scn, 15.0, 0.01)
        out.append(r.bumper_gap.min())
    assert out[0] >= out[1] - 1e-9 >= out[2] - 2e-9


@pytest.mark.skipif(not (ROOT / "results" / "margins.json").exists(), reason="results not generated yet")
def test_committed_results_match_a_fresh_computation(ctx):
    _, margins = ex.gang_of_four(ctx)
    saved = json.loads((ROOT / "results" / "margins.json").read_text())
    for ctrl in margins:
        for k, v in margins[ctrl].items():
            assert saved[ctrl][k] == pytest.approx(v, rel=1e-6, abs=1e-9), (ctrl, k)


def test_only_total_loop_delay_matters_for_a_time_invariant_controller_at_rest(ctx):
    """Sensor delay and actuator delay give bit-identical trajectories: a causal time-invariant controller that starts
    at rest commutes with a pure delay (the observer is fed the commanded input). So the two robustness sweeps are
    one sweep; this is a property of the loop, not a bug. It must break when the controller is not at rest."""
    scn, _ = ex.matrix_scenarios(ctx)["realistic_stop"]

    def run(**kw):
        r = simulate(ex.make_plant("nonlinear", ctx), ex.make_controller("lqr_obs", ctx), scn, 100.0, 0.01, T_end=40, **kw)
        return r.e
    none, s, a, split = run(), run(sensor_delay=0.4), run(actuator_delay=0.4), run(sensor_delay=0.1, actuator_delay=0.3)
    assert np.array_equal(s, a) and np.array_equal(s, split)
    assert np.max(np.abs(s - none)) > 0.1            # the delay really changes the response


# ---------------------------------------------------------------- top speed of the nonlinear plant
def test_top_speed_of_the_nonlinear_plant_in_second_gear(ctx):
    veh = ctx.veh
    assert veh.force(40.0, 1.0) == pytest.approx(229.8, abs=0.5)      # still accelerating at 40 m/s
    assert veh.force(42.0, 1.0) == pytest.approx(-503.7, abs=0.5)     # decelerating at 42 m/s
    v_top = veh.top_speed(1.0)
    assert v_top == pytest.approx(40.64, abs=0.01)
    assert veh.force(v_top, 1.0) == pytest.approx(0.0, abs=1e-6)
    assert veh.alpha == 25.0                                         # 2nd gear: no shifting in the model
    assert veh.alpha * v_top > 2 * veh.omega_m                       # far beyond the engine map: extrapolated


def test_source_style_profiles_exceed_the_top_speed_and_the_follower_falls_behind(ctx):
    v_top = ctx.veh.top_speed(1.0)
    for name in ("src_rolling", "q2_rolling"):
        scn, _ = ex.matrix_scenarios(ctx)[name]
        out = {}
        for kind in ("nonlinear", "linear_full"):
            r = simulate(ex.make_plant(kind, ctx), ex.make_controller("lqr_obs", ctx), scn, 100.0, 0.01)
            out[kind] = (r.vA.max(), r.vB.max(), np.max(np.abs(r.e)))
        assert out["nonlinear"][0] > v_top
        assert out["nonlinear"][1] == pytest.approx(v_top, abs=0.05)       # follower saturates at the force balance
        assert out["nonlinear"][2] > 1000.0                                 # over a kilometre behind
        assert out["linear_full"][1] > v_top + 10                           # negative case: the linear plant has no ceiling
        # P3C (4.2): the ceiling 1 - u_ref = 0.936 gives 14.0 m here (was < 10 m with 1.0). Not an accommodation: tests/test_p3c.py shows
        # an a-priori saturation model (no controller) predicts 14.1 m, so the bound is tied to physics. Still far below the nonlinear > 1000 m.
        assert out["linear_full"][2] < 20.0 and out["linear_full"][2] < out["nonlinear"][2] / 50


def test_realistic_profiles_stay_below_the_top_speed(ctx):
    v_top = ctx.veh.top_speed(1.0)
    for name in ("realistic_rolling", "realistic_stop", "src_standard"):
        scn, _ = ex.matrix_scenarios(ctx)[name]
        r = simulate(ex.make_plant("nonlinear", ctx), ex.make_controller("lqr_obs", ctx), scn, 100.0, 0.01)
        assert r.vA.max() < v_top and r.vB.max() < v_top, name


# ---------------------------------------------------------------- observer input and delay equivalence
def test_sensor_and_actuator_delay_differ_when_the_observer_is_fed_the_applied_input(ctx):
    scn, _ = ex.matrix_scenarios(ctx)["realistic_stop"]

    def run(obs_in, **kw):
        r = simulate(ex.make_plant("nonlinear", ctx), ex.make_controller("lqr_obs", ctx), scn, 100.0, 0.01, T_end=40,
                     observer_input=obs_in, **kw)
        return r.e
    # commanded input (default): the two delays coincide exactly (previous test)
    assert np.array_equal(run("commanded", sensor_delay=0.4), run("commanded", actuator_delay=0.4))
    # applied (delayed) input: the observer then models the real plant input, the equivalence breaks
    s, a = run("applied", sensor_delay=0.4), run("applied", actuator_delay=0.4)
    assert np.max(np.abs(s - a)) > 0.05
    # without any delay both observer variants are identical (applied == commanded)
    assert np.array_equal(run("applied"), run("commanded"))
    with pytest.raises(ValueError):
        run("bogus")
