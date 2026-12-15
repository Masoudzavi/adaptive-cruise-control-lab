"""Analytic lower gain margins (Routh / Hurwitz) compared with python-control.

Both loops are conditionally stable: with the loop gain scaled by k, the closed loop is stable only for k above a
threshold k_min < 1 (integral action plus a double-integrator-like plant), and in the linear model there is no
upper limit. python-control's `margin` reports k_min as the 'gain margin' (a factor below 1).
"""
import control as ct
import numpy as np
import pytest
import sympy as sp

from acc_lab.analysis import lqr_observer_controller, peaks_and_margins, pid_tf, plant_tf
from conftest import Q2_FL, Q2_GL


def _scaled_poles(P, C, k):
    return np.asarray(ct.poles(ct.feedback(k * P * C, 1)))


def test_pid_routh_lower_gain_margin(gains, lin, veh):
    # characteristic polynomial of 1 + k P C:  m s^3 + (F_L + k G_L kD) s^2 + k G_L kP s + k G_L kI
    # Routh (all coefficients positive for k > 0):  (F_L + k G_L kD)(k G_L kP) > m (k G_L kI)
    #   <=>  k > k_min = (m kI/kP - F_L) / (G_L kD)
    k_min = (veh.m * gains.kI / gains.kP - lin.F_L) / (lin.G_L * gains.kD)
    assert k_min == pytest.approx(0.04465, abs=5e-5)
    P, C = plant_tf(lin.F_L, lin.G_L, veh.m), pid_tf(gains)
    gm = peaks_and_margins(P * C)["gain_margin"]
    assert gm == pytest.approx(k_min, rel=1e-4)
    # direct check on the poles: stable just above, unstable just below, stable far above (no upper limit)
    assert np.all(_scaled_poles(P, C, 1.02 * k_min).real < 0)
    assert np.any(_scaled_poles(P, C, 0.98 * k_min).real > 0)
    for k in (10.0, 1e3, 1e5):
        assert np.all(_scaled_poles(P, C, k).real < 0), k


def test_a_wrong_formula_would_not_match(gains, lin, veh):
    # negative case: dropping F_L from the numerator gives a value that python-control rejects
    wrong = (veh.m * gains.kI / gains.kP) / (lin.G_L * gains.kD)
    gm = peaks_and_margins(plant_tf(lin.F_L, lin.G_L, veh.m) * pid_tf(gains))["gain_margin"]
    assert abs(wrong - gm) / gm > 0.1


def _poly_coeffs(num, den):
    return [float(x) for x in np.atleast_1d(num).ravel()], [float(x) for x in np.atleast_1d(den).ravel()]


def _hurwitz_k_min(Dp, Np, Dc, Nc):
    """Lower gain margin via Hurwitz minors. Closed-loop polynomial: chi_k(s) = Dp Dc + k Np Nc.

    Returns (k_min, k_upper_crossings): k_min is the largest positive real root of any Hurwitz minor at which
    stability is lost going down; the second value lists positive roots above k_min (must be empty: no upper limit).
    """
    s, k = sp.symbols("s k")
    P = lambda c: sum(sp.Float(ci) * s ** (len(c) - 1 - i) for i, ci in enumerate(c))  # noqa: E731
    chi = sp.Poly(sp.expand(P(Dp) * P(Dc) + k * P(Np) * P(Nc)), s)
    a = chi.all_coeffs()
    lead = a[0]
    a = [c / lead for c in a]
    n = len(a) - 1
    H = sp.zeros(n, n)
    for i in range(n):
        for j in range(n):
            idx = 2 * (j + 1) - (i + 1)
            if 0 <= idx <= n:
                H[i, j] = a[idx]
    roots = set()
    for m in range(1, n + 1):
        dm = sp.Poly(sp.expand(H[:m, :m].det(method="berkowitz")), k)
        for r in np.roots([float(c) for c in dm.all_coeffs()]):
            if abs(r.imag) < 1e-9 and r.real > 1e-9:
                roots.add(round(float(r.real), 10))
    return sorted(roots)


def test_lqr_observer_lower_gain_margin_from_hurwitz_minors(lqr_q2, veh):
    P = plant_tf(Q2_FL, Q2_GL, veh.m)
    Css = lqr_observer_controller(lqr_q2, Q2_FL, Q2_GL, veh.m, [-2.0, -6.0])
    Ctf = ct.ss2tf(Css)
    Np, Dp = _poly_coeffs(P.num[0][0], P.den[0][0])
    Nc, Dc = _poly_coeffs(Ctf.num[0][0], Ctf.den[0][0])
    roots = _hurwitz_k_min(Dp, Np, Dc, Nc)
    L = P * Css
    gm = peaks_and_margins(L)["gain_margin"]
    # the largest positive root of the Hurwitz minors is where stability is lost for decreasing k
    k_min = max(roots)
    assert k_min == pytest.approx(gm, rel=2e-3)
    assert np.all(_scaled_poles(P, Css, 1.02 * k_min).real < 0)
    assert np.any(_scaled_poles(P, Css, 0.98 * k_min).real > 0)
    for k in (10.0, 1e3):
        assert np.all(_scaled_poles(P, Css, k).real < 0), k  # no upper limit in the linear model
