"""PID with back-calculation anti-windup, LQR with integral action, and their design routines."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import scipy.linalg as sla

from .config import load_config, require
from .observer import Observer
from .vehicle import Linearisation


# ---------------------------------------------------------------- PID design
@dataclass(frozen=True)
class PIDGains:
    kP: float
    kI: float
    kD: float

    def closed_loop_poles(self, lin: Linearisation, m: float) -> np.ndarray:
        """Roots of s^3 + ((F_L+G_L kD)/m) s^2 + (G_L kP/m) s + G_L kI/m."""
        return np.roots([1, (lin.F_L + lin.G_L * self.kD) / m, lin.G_L * self.kP / m, lin.G_L * self.kI / m])


def pid_gains(lin: Linearisation, m: float, zeta: float, wn: float, tau0: float) -> PIDGains:
    """Match the closed-loop cubic to (s + tau0)(s^2 + 2 zeta wn s + wn^2) (code mapping, ERRATA E3)."""
    kD = ((2 * zeta * wn + tau0) * m - lin.F_L) / lin.G_L
    kP = ((wn**2 + 2 * zeta * wn * tau0) * m) / lin.G_L
    kI = (wn**2 * tau0 * m) / lin.G_L
    return PIDGains(kP, kI, kD)


def pid_gains_from_config(lin: Linearisation, m: float, cfg=None) -> PIDGains:
    c = (cfg or load_config("controllers.yaml"))["pid"]
    return pid_gains(lin, m, require(c["zeta"]), require(c["wn"]), require(c["tau0"]))


# ---------------------------------------------------------------- LQR design
@dataclass(frozen=True)
class LQRDesign:
    A: np.ndarray
    B: np.ndarray
    Q: np.ndarray
    R: np.ndarray
    P: np.ndarray
    K: np.ndarray            # 1x3, u = -K [e, e_dot, eta]
    poles: np.ndarray
    care_residual: float     # Frobenius norm of A'P+PA-PBR^-1B'P+Q
    care_residual_rel: float  # same, divided by Frobenius norm of Q
    sigma_lambda: float
    tau_bound: float


def augmented_plant(F_L: float, G_L: float, m: float):
    """State [e, e_dot, eta] with eta_dot = e (integral of the distance error)."""
    A = np.array([[0, 1, 0], [0, -F_L / m, 0], [1, 0, 0]], dtype=float)
    B = np.array([[0.0], [-G_L / m], [0.0]])
    return A, B


def lqr_design(F_L: float, G_L: float, m: float, Q_ratio, alpha_scale: float, R: float) -> LQRDesign:
    A, B = augmented_plant(F_L, G_L, m)
    Q = alpha_scale * np.diag(Q_ratio)
    Rm = np.array([[R]], dtype=float)
    P = sla.solve_continuous_are(A, B, Q, Rm)
    K = np.linalg.solve(Rm, B.T @ P)
    res = A.T @ P + P @ A - P @ B @ np.linalg.solve(Rm, B.T @ P) + Q
    Qbar = Q + K.T @ Rm @ K
    lamP, lamQb = np.linalg.eigvalsh(P), np.linalg.eigvalsh(Qbar)
    return LQRDesign(A, B, Q, Rm, P, K, np.linalg.eigvals(A - B @ K),
                     float(np.linalg.norm(res)), float(np.linalg.norm(res) / np.linalg.norm(Q)),
                     float(np.sqrt(lamP.max() / lamP.min())), float(2 * lamP.max() / lamQb.min()))


def lqr_design_from_config(F_L: float, G_L: float, m: float, cfg=None) -> LQRDesign:
    q = (cfg or load_config("controllers.yaml"))["lqr"]
    return lqr_design(F_L, G_L, m, require(q["Q_ratio"]), require(q["alpha_scale"]), require(q["R"]))


# ---------------------------------------------------------------- run-time controllers
class PIDController:
    """u = kP e + kD e_dot + kI eta (plant gain is negative: positive u shrinks e), saturated.

    Anti-windup (back-calculation): eta_dot = e + (u_sat - u_unsat)/(Tt kI); Tt=None disables it.
    e_dot comes from the radar-rate measurement ("measured") or from the shared observer ("observer").
    """

    def __init__(self, gains: PIDGains, u_min: float, u_max: float, Tt: float | None,
                 rate_source: str = "measured", observer: Observer | None = None):
        if rate_source == "observer" and observer is None:
            raise ValueError("rate_source='observer' needs an Observer")
        self.g, self.u_min, self.u_max, self.Tt = gains, u_min, u_max, Tt
        self.rate_source, self.observer = rate_source, observer
        self.reset()

    def reset(self):
        self.eta, self.u, self.u_unsat = 0.0, 0.0, 0.0
        if self.observer is not None:
            self.observer.reset()

    def update(self, dt: float, e_meas: float, edot_meas: float | None = None) -> float:
        if self.rate_source == "observer":
            edot = self.observer.step(dt, e_meas, self.u)[1]
        else:
            if edot_meas is None:
                raise ValueError("rate_source='measured' needs edot_meas")
            edot = edot_meas
        self.u_unsat = self.g.kP * e_meas + self.g.kD * edot + self.g.kI * self.eta
        self.u = min(max(self.u_unsat, self.u_min), self.u_max)
        aw = 0.0 if self.Tt is None else (self.u - self.u_unsat) / (self.Tt * self.g.kI)
        self.eta += dt * (e_meas + aw)
        return self.u

    @property
    def saturated(self) -> bool:
        return self.u != self.u_unsat


class LQRObserverController:
    """u = -K [y, e_dot_hat, eta] with observer and back-calculation gain k_aw (source: eta_dot = e + k_aw (u - u_unsat))."""

    def __init__(self, design: LQRDesign, observer: Observer, u_min: float, u_max: float, k_aw: float):
        self.K = design.K.ravel()
        self.observer, self.u_min, self.u_max, self.k_aw = observer, u_min, u_max, k_aw
        self.reset()

    def reset(self):
        self.eta, self.u, self.u_unsat = 0.0, 0.0, 0.0
        self.observer.reset()

    def update(self, dt: float, e_meas: float, edot_meas: float | None = None) -> float:
        xh = self.observer.step(dt, e_meas, self.u)
        self.u_unsat = float(-self.K @ np.array([e_meas, xh[1], self.eta]))
        self.u = min(max(self.u_unsat, self.u_min), self.u_max)
        self.eta += dt * (e_meas + self.k_aw * (self.u - self.u_unsat))
        return self.u

    @property
    def saturated(self) -> bool:
        return self.u != self.u_unsat
