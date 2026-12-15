"""Frequency-domain analysis: loop transfer functions, Gang of Four and margins (correct sign convention).

Convention: P(s) = G_L/(m s^2 + F_L s) maps throttle increment u to *minus* the distance error (y = -e, so a
positive u shrinks e). The controller acts as u = C(s) e. The loop L = P C is closed with negative feedback:
1 + L = 0 is the characteristic equation. The source scripts used P = -G_L/(...) together with 1/(1+PC), i.e.
positive feedback (ERRATA E4/E5); `*_as_coded` functions reproduce that for the negative tests only.
"""
from __future__ import annotations

import control as ct
import numpy as np

from .controllers import LQRDesign, PIDGains
from .observer import observer_gain, plant_matrices


def plant_tf(F_L: float, G_L: float, m: float) -> ct.TransferFunction:
    return ct.tf([G_L], [m, F_L, 0])


def pid_tf(g: PIDGains) -> ct.TransferFunction:
    return ct.tf([g.kD, g.kP, g.kI], [1, 0])


def lqr_observer_controller(design: LQRDesign, F_L: float, G_L: float, m: float, obs_poles) -> ct.StateSpace:
    """Controller u = C(s) e realised as observer (2 states) + integrator (1 state), input e, output u."""
    Ao, Bo, Co = plant_matrices(F_L, G_L, m)
    L = observer_gain(Ao, Co, obs_poles)
    K = design.K.ravel()
    E2 = np.array([[0.0, 1.0]])
    Ahat = (Ao - L @ Co) - Bo * K[1] @ E2
    A12 = -Bo * K[2]
    Ac = np.block([[Ahat, A12], [np.zeros((1, 2)), np.zeros((1, 1))]])
    Bc = np.vstack([L - Bo * K[0], [[1.0]]])
    Cc = np.hstack([-K[1] * E2, [[-K[2]]]])
    return ct.ss(Ac, Bc, Cc, [[-K[0]]])




def gang_of_four(P, C) -> dict:
    """S, T, PS, CS for negative feedback of L = P C (P: u -> -e, C: e -> u)."""
    L = P * C
    S = ct.feedback(1, L)
    return {"L": L, "S": S, "T": ct.feedback(L, 1), "PS": ct.feedback(P, C), "CS": ct.feedback(C, P)}


def closed_loop_poles(P, C) -> np.ndarray:
    return np.asarray(ct.poles(ct.feedback(P * C, 1)))


def peaks_and_margins(L, w=None) -> dict:
    """Ms, Mt (peak |S|, |T|), gain and phase margins of L. Frequencies in rad/s."""
    w = np.logspace(-3, 3, 4000) if w is None else w
    Lw = np.asarray(L(1j * w)).squeeze()
    S, T = 1 / (1 + Lw), Lw / (1 + Lw)
    gm, pm, wpc, wgc = ct.margin(L)
    return {"Ms": float(np.max(np.abs(S))), "Mt": float(np.max(np.abs(T))),
            "gain_margin": float(gm), "phase_margin_deg": float(pm), "w_pc": float(wpc), "w_gc": float(wgc)}


# ---- as-coded (wrong sign) loops, kept ONLY to reproduce and test the errata ----
def pid_loop_as_coded(g: PIDGains, F_L: float, G_L: float, m: float):
    """CMS HW8.mlx:116-118: P = -G_L/(m s^2+F_L s), C = +PID, S = 1/(1+PC)."""
    P = ct.tf([-G_L], [m, F_L, 0])
    return P * pid_tf(g)


def q2_loop_as_coded(design: LQRDesign, F_L: float, G_L: float, m: float, obs_poles):
    """CMS HW8 Q2.mlx:152-168: 3-state plant ss(A,B,C,0) (already contains eta) in series with the controller."""
    A, B = design.A, design.B
    Pss = ct.ss(A, B, np.array([[1.0, 0, 0]]), [[0.0]])
    Css = lqr_observer_controller(design, F_L, G_L, m, obs_poles)
    return ct.series(Pss, Css)


def pid_observer_controller(g: PIDGains, F_L: float, G_L: float, m: float, obs_poles) -> ct.StateSpace:
    """Matched-sensor PID: u = kP e + kD e_dot_hat + kI eta, e_dot_hat from the shared 2-state observer (input e)."""
    Ao, Bo, Co = plant_matrices(F_L, G_L, m)
    L = observer_gain(Ao, Co, obs_poles)
    E2 = np.array([[0.0, 1.0]])
    Ahat = Ao - L @ Co + Bo * g.kD @ E2
    Ac = np.block([[Ahat, Bo * g.kI], [np.zeros((1, 2)), np.zeros((1, 1))]])
    Bc = np.vstack([L + Bo * g.kP, [[1.0]]])
    Cc = np.hstack([g.kD * E2, [[g.kI]]])
    return ct.ss(Ac, Bc, Cc, [[g.kP]])


def delay_margin(L) -> float:
    """Smallest pure delay (s) that destabilises the loop, at the first gain crossover: PM/w_gc. NaN if none."""
    gm, pm, wpc, wgc = ct.margin(L)
    return float(np.deg2rad(pm) / wgc) if np.isfinite(wgc) and wgc > 0 else float("nan")
