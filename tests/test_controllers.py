import numpy as np
import pytest
import scipy.linalg as sla

from acc_lab.controllers import LQRDesign, PIDController, PIDGains
from reference import *  # noqa: F401,F403


def test_pid_gains_and_poles(gains, lin, veh):
    assert (gains.kP, gains.kI, gains.kD) == pytest.approx((KP, KI, KD), abs=5e-7)
    poles = np.sort(gains.closed_loop_poles(lin, veh.m).real)
    assert poles == pytest.approx(np.sort(PID_POLES), abs=2e-5)
    assert 1 / min(abs(poles)) == pytest.approx(4.658, abs=2e-3)


def test_wrong_gains_do_not_give_the_design_poles(lin, veh):
    bad = PIDGains(KP * 1.5, KI, KD)  # negative case
    assert not np.allclose(np.sort(bad.closed_loop_poles(lin, veh.m).real), np.sort(PID_POLES), atol=1e-2)


def test_lqr_gain_and_complex_poles(lqr_q2):
    assert lqr_q2.K.ravel() == pytest.approx(LQR_K, abs=5e-6)
    p = lqr_q2.poles
    assert np.sum(np.abs(p.imag) > 0.1) == 2, "the slow poles are a complex pair, not 'equal real poles' (ERRATA E9)"
    assert np.min(p.real) == pytest.approx(LQR_REAL_POLE, abs=1e-3)
    pair = p[p.imag > 0][0]
    assert (pair.real, pair.imag) == pytest.approx((LQR_PAIR[0], LQR_PAIR[1]), abs=2e-5)
    assert np.all(p.real < 0)


def test_lyapunov_diagnostics(lqr_q2):
    assert lqr_q2.sigma_lambda == pytest.approx(SIGMA, abs=5e-4)
    assert lqr_q2.tau_bound == pytest.approx(TAU_BOUND, abs=5e-3)


def _residual(d: LQRDesign, P):
    return np.linalg.norm(d.A.T @ P + P @ d.A - P @ d.B @ np.linalg.solve(d.R, d.B.T @ P) + d.Q)


def test_care_residual_is_zero(lqr_q2):
    assert lqr_q2.care_residual < 1e-10
    assert lqr_q2.care_residual_rel < 1e-12


def test_care_residual_detects_a_wrong_solution(lqr_q2):
    assert _residual(lqr_q2, lqr_q2.P * 1.01) > 1e-2  # negative case: residual must be able to fail
    # also the ARE has a second, non-stabilising solution; it must not be returned
    assert np.all(np.linalg.eigvalsh(lqr_q2.P) > 0)


def test_lqr_gain_is_optimal_not_just_stabilising(lqr_q2):
    # cost of u=-Kx from x0 is x0' P x0; any perturbed stabilising gain costs more
    A, B, Q, R, K = lqr_q2.A, lqr_q2.B, lqr_q2.Q, lqr_q2.R, lqr_q2.K
    x0 = np.array([1.0, 0.0, 0.0])

    def cost(Kx):
        Acl = A - B @ Kx
        X = sla.solve_continuous_lyapunov(Acl.T, -(Q + Kx.T @ R @ Kx))
        return x0 @ X @ x0
    assert cost(K) == pytest.approx(x0 @ lqr_q2.P @ x0, rel=1e-8)
    assert cost(K * 1.2) > cost(K) and cost(K * 0.8) > cost(K)


def test_pid_saturates_and_flags_it(gains):
    c = PIDController(gains, -1.2, 1.2, 0.1)
    u = c.update(0.01, 1000.0, 0.0)
    assert u == 1.2 and c.saturated


def test_pid_rate_source_validation(gains):
    with pytest.raises(ValueError):
        PIDController(gains, -1, 1, 0.1, rate_source="observer")
    with pytest.raises(ValueError):
        PIDController(gains, -1, 1, 0.1).update(0.01, 1.0, None)
