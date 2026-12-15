import numpy as np
import pytest

from acc_lab import scenarios as S
from acc_lab.metrics import iae, peak_abs, time_at_saturation
from acc_lab.replay import replay_pid, replay_q2
from conftest import Q2_FL, Q2_GL
from reference import *  # noqa: F401,F403


def _pid(scn, gains, lin, veh, **kw):
    return replay_pid(scn, gains, lin, veh.m, 1.2, 0.1, **kw)


def test_pid_standard_replay_as_written_matches_saved_output(gains, lin, veh):
    r = _pid(S.pid_standard(True), gains, lin, veh)
    # peak |u| and the reversing leader/follower reproduce the saved figure (ERRATA E1)
    assert peak_abs(r.u) == pytest.approx(PID_STD_PEAK_U, abs=5e-5)
    assert r.vA.min() == pytest.approx(PID_STD_VA_MIN, abs=5e-3)
    assert r.vB.min() == pytest.approx(PID_STD_VB_MIN, abs=5e-3)
    assert r.vA.max() == pytest.approx(LEADER_PEAKS["pid_standard"], abs=5e-3)
    # IAE depends on the solver's output grid (trapz on adaptive steps): 4 decimals need a tight tolerance
    assert iae(r.t, r.e) == pytest.approx(PID_STD_IAE, abs=5e-4)


def test_saved_iae_is_the_converged_integral(gains, lin, veh):
    r = _pid(S.pid_standard(True), gains, lin, veh, rtol=1e-10, atol=1e-12)
    assert iae(r.t, r.e) == pytest.approx(PID_STD_IAE, abs=5e-5)


def test_intended_profile_does_not_reproduce_the_saved_output(gains, lin, veh):
    # negative case: replaying the INTENDED profile gives the Research Kit v2 mismatch (IAE ~29.1, peak ~0.80)
    r = _pid(S.pid_standard(False), gains, lin, veh)
    assert abs(iae(r.t, r.e) - PID_STD_IAE) > 1.0
    assert abs(peak_abs(r.u) - PID_STD_PEAK_U) > 0.05
    assert r.vA.min() == pytest.approx(0.0, abs=1e-3)   # intended profile stops at rest, never reverses


def test_pid_full_stop_follower_reverses_in_the_replay(gains, lin, veh):
    r = _pid(S.pid_stop(), gains, lin, veh)
    assert r.vB.min() == pytest.approx(PID_STOP_VB_MIN, abs=5e-4)
    assert r.vA.max() == pytest.approx(LEADER_PEAKS["pid_stop"], abs=5e-3)


def test_pid_rolling_leader_peak(gains, lin, veh):
    assert _pid(S.pid_rolling(), gains, lin, veh).vA.max() == pytest.approx(LEADER_PEAKS["pid_rolling"], abs=5e-3)


def _q2(scn, lqr_q2, veh):
    return replay_q2(scn, lqr_q2, Q2_FL, Q2_GL, veh.m, -1.2, 1.0, [-2.0, -6.0], 3.0)


def test_q2_stop_replay(lqr_q2, veh):
    r = _q2(S.q2_stop(), lqr_q2, veh)
    assert peak_abs(r.e) == pytest.approx(Q2_STOP_MAXE, abs=5e-6)
    assert r.vB.min() == pytest.approx(Q2_STOP_VB_MIN, abs=5e-4)
    assert r.vA.max() == pytest.approx(LEADER_PEAKS["q2_stop"], abs=5e-3)
    assert peak_abs(r.u) == pytest.approx(1.2, abs=1e-9)


def test_q2_rolling_replay(lqr_q2, veh):
    r = _q2(S.q2_rolling(), lqr_q2, veh)
    assert r.vA.max() == pytest.approx(LEADER_PEAKS["q2_rolling"], abs=5e-3)
    assert r.time_at_saturation == pytest.approx(Q2_ROLLING_SAT_TIME, abs=0.011)


def test_q2_replay_with_wrong_observer_poles_does_not_match(lqr_q2, veh):
    # negative case: the match above is not generic; changing the observer changes max|e|
    r = replay_q2(S.q2_stop(), lqr_q2, Q2_FL, Q2_GL, veh.m, -1.2, 1.0, [-1.0, -3.0], 3.0)
    assert abs(peak_abs(r.e) - Q2_STOP_MAXE) > 1e-3
