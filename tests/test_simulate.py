import numpy as np
import pytest

from acc_lab import scenarios as S
from acc_lab.controllers import LQRObserverController, PIDController
from acc_lab.metrics import peak_abs
from acc_lab.observer import Observer
from acc_lab.scenarios import Scenario
from acc_lab.simulate import Plant, simulate
from conftest import Q2_FL, Q2_GL

GAP = 15.0  # source script value; open question Q1


class ZeroController:
    u_unsat, saturated, eta = 0.0, False, 0.0
    def reset(self): pass
    def update(self, dt, e, edot=None): return 0.0


def _pid(gains, lo=-1.2, hi=1.2, Tt=0.1):
    return PIDController(gains, lo, hi, Tt)


def test_equilibrium_is_preserved_by_every_plant(veh, lin):
    sc = Scenario("steady", lambda t, v: 0.0, veh.v_lin, 10.0, True, GAP)
    for kind in ("reduced", "linear_full", "nonlinear"):
        r = simulate(Plant(kind, veh, lin), ZeroController(), sc, GAP, 0.01)
        assert peak_abs(r.e) < 1e-6, kind


def test_equilibrium_test_can_fail(veh, lin):
    # negative case: a leader running away from the follower must create error
    sc = Scenario("run", lambda t, v: 1.0 if t > 1 else 0.0, veh.v_lin, 5.0, True, GAP)
    assert peak_abs(simulate(Plant("linear_full", veh, lin), ZeroController(), sc, GAP, 0.01).e) > 1.0


def test_leader_speed_term_matters_away_from_the_linearisation_point(veh, lin, gains):
    sc = Scenario("fast", lambda t, v: 0.0, 30.0, 40.0, True, GAP)
    red = simulate(Plant("reduced", veh, lin), _pid(gains), sc, GAP, 0.01)
    full = simulate(Plant("linear_full", veh, lin), _pid(gains), sc, GAP, 0.01)
    assert peak_abs(red.e) < 1e-9          # reduced model: constant-speed leader never disturbs e
    assert peak_abs(full.e) > 0.05         # correct model: the omitted (F_L/m)(v_A - v_0) term disturbs e


def test_dt_convergence_is_first_order(veh, lin, gains):
    sc = S.pid_standard(as_written=False)
    run = lambda dt: simulate(Plant("linear_full", veh, lin), _pid(gains), sc, GAP, dt)  # noqa: E731
    ref = run(0.00125)
    err = {dt: np.max(np.abs(run(dt).e - ref.e[:: int(round(dt / 0.00125))])) for dt in (0.04, 0.02, 0.01, 0.005)}
    ratios = [err[a] / err[b] for a, b in ((0.04, 0.02), (0.02, 0.01), (0.01, 0.005))]
    assert all(1.6 < r < 2.6 for r in ratios), (err, ratios)
    assert err[0.005] < 5e-3


def test_saturation_limits_are_respected_and_flagged(veh, lin, gains):
    r = simulate(Plant("reduced", veh, lin), _pid(gains, -0.3, 0.3), S.pid_standard(False), GAP, 0.01)
    assert np.max(r.u) <= 0.3 + 1e-12 and np.min(r.u) >= -0.3 - 1e-12
    assert np.all(r.saturated[np.abs(r.u_unsat) > 0.3 + 1e-12])
    assert r.saturated.any()


def test_anti_windup_bounds_the_integrator(veh, lin, gains):
    sc = S.pid_standard(False)
    with_aw = simulate(Plant("reduced", veh, lin), _pid(gains, -0.3, 0.3, 0.1), sc, GAP, 0.01)
    without = simulate(Plant("reduced", veh, lin), _pid(gains, -0.3, 0.3, None), sc, GAP, 0.01)
    assert np.max(np.abs(with_aw.extras["eta"])) < 0.5 * np.max(np.abs(without.extras["eta"]))
    assert peak_abs(with_aw.e) < peak_abs(without.e)


def test_follower_never_reverses_in_the_nonlinear_model(veh, lin, gains):
    r = simulate(Plant("nonlinear", veh, lin, brake_force_max=6000.0), _pid(gains), S.pid_stop(), GAP, 0.01)
    assert r.vB.min() >= 0.0 and np.all(np.diff(r.xB) >= -1e-12)


def test_no_reverse_check_can_fail(veh, lin, gains):
    # negative case: the same stop without the constraint reverses, as the historical replay does (ERRATA E8)
    p = Plant("reduced", veh, lin, enforce_no_reverse=False)
    assert simulate(p, _pid(gains), S.pid_stop(), GAP, 0.01).vB.min() < -1.0


def _braking_leader():
    return Scenario("hard_brake", lambda t, v: -4.905 if (t >= 1 and v > 0) else 0.0, 20.0, 30.0, True, GAP)


def test_collision_is_detected_when_braking_is_insufficient(veh, lin, gains):
    # test fixtures (assumed, not config values): vehicle length 4.5 m, brake force 500 N at u=-1
    p = Plant("nonlinear", veh, lin, brake_force_max=500.0, vehicle_length=4.5)
    r = simulate(p, _pid(gains), _braking_leader(), GAP, 0.01)
    assert r.collision_time is not None and 1.0 < r.collision_time < 10.0
    assert r.xA[-1] - r.xB[-1] - 4.5 <= 0.0


def test_no_collision_with_sufficient_braking(veh, lin, gains):
    p = Plant("nonlinear", veh, lin, brake_force_max=20000.0, vehicle_length=4.5)
    r = simulate(p, _pid(gains), _braking_leader(), GAP, 0.01)
    assert r.collision_time is None
    assert np.min(r.xA - r.xB - 4.5) > 5.0


def test_lqr_observer_controller_runs_in_the_same_engine(veh, lin, lqr_q2):
    c = LQRObserverController(lqr_q2, Observer(Q2_FL, Q2_GL, veh.m, [-2.0, -6.0]), -1.2, 1.0, 3.0)
    r = simulate(Plant("linear_full", veh, lin), c, S.pid_standard(False), GAP, 0.01)
    assert np.isfinite(r.e).all() and r.u.max() <= 1.0 + 1e-12 and r.u.min() >= -1.2 - 1e-12


def test_brake_force_must_be_given_for_braking(veh, lin, gains):
    with pytest.raises(ValueError, match="Q3"):
        simulate(Plant("nonlinear", veh, lin), _pid(gains), _braking_leader(), GAP, 0.01)


def test_nonlinear_plant_cannot_reverse_even_if_the_flag_is_off(veh, lin, gains):
    # The follower must really come to rest here (otherwise the test proves nothing). Found while testing: the force
    # model's standstill branch alone leaves a -0.02 m/s dip inside one step, so the clamp is unconditional.
    p = Plant("nonlinear", veh, lin, brake_force_max=20000.0, enforce_no_reverse=False)
    r = simulate(p, _pid(gains), _braking_leader(), GAP, 0.01)
    assert r.vB[-1] == 0.0 and r.vA[-1] == 0.0
    assert r.vB.min() >= 0.0
