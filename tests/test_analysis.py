import control as ct
import numpy as np
import pytest

from acc_lab.analysis import (closed_loop_poles, gang_of_four, lqr_observer_controller, peaks_and_margins,
                              pid_loop_as_coded, pid_tf, plant_tf, q2_loop_as_coded)
from conftest import Q2_FL, Q2_GL
from reference import *  # noqa: F401,F403


def test_pid_loop_poles_equal_the_design_poles(gains, lin, veh):
    p = np.sort(closed_loop_poles(plant_tf(lin.F_L, lin.G_L, veh.m), pid_tf(gains)).real)
    assert p == pytest.approx(np.sort(PID_POLES), abs=2e-5)


def test_lqr_observer_loop_obeys_the_separation_principle(lqr_q2, veh):
    P = plant_tf(Q2_FL, Q2_GL, veh.m)
    C = lqr_observer_controller(lqr_q2, Q2_FL, Q2_GL, veh.m, [-2.0, -6.0])
    got = np.sort_complex(closed_loop_poles(P, C))
    want = np.sort_complex(np.concatenate([lqr_q2.poles, [-2.0, -6.0]]))
    assert got == pytest.approx(want, abs=1e-6)
    assert np.all(got.real < 0)


def test_gang_of_four_identities_and_no_peaking(gains, lin, veh):
    P, C = plant_tf(lin.F_L, lin.G_L, veh.m), pid_tf(gains)
    g = gang_of_four(P, C)
    w = 1j * np.logspace(-2, 2, 50)
    assert np.allclose(g["S"](w) + g["T"](w), 1.0)
    assert np.allclose(g["PS"](w), P(w) * g["S"](w)) and np.allclose(g["CS"](w), C(w) * g["S"](w))
    m = peaks_and_margins(g["L"])
    assert m["Ms"] < 1.0 + 1e-3          # no sensitivity peaking (report claim, now measured)
    assert m["phase_margin_deg"] > 45


def test_as_coded_pid_loop_is_unstable(gains, lin, veh):
    # negative case reproducing ERRATA E4: positive feedback gives the +3.5296 RHP pole
    poles = ct.poles(ct.feedback(pid_loop_as_coded(gains, lin.F_L, lin.G_L, veh.m), 1))
    assert max(poles.real) == pytest.approx(GOF_RHP_PID, abs=1e-4)


def test_as_coded_q2_loop_is_unstable_and_has_a_duplicated_integrator(lqr_q2, veh):
    # negative case reproducing ERRATA E5
    poles = ct.poles(ct.feedback(q2_loop_as_coded(lqr_q2, Q2_FL, Q2_GL, veh.m, [-2.0, -6.0]), 1))
    assert max(poles.real) == pytest.approx(GOF_RHP_Q2, abs=1e-4)
    assert np.min(np.abs(poles)) < 1e-8   # the 3-state plant already holds eta: pole at the origin
