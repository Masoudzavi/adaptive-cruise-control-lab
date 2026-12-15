"""Level 1, historical replay: the source equations exactly as written, bugs included.

Reproduces the saved outputs of the two HW8 scripts. Nothing here is corrected (reduced model, no no-reverse
constraint, PID sign conventions as coded). Use `simulate.py` for the corrected studies.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.integrate import solve_ivp

from .controllers import LQRDesign, PIDGains
from .observer import observer_gain, plant_matrices
from .scenarios import Scenario
from .vehicle import Linearisation


@dataclass
class ReplayResult:
    t: np.ndarray
    e: np.ndarray
    edot: np.ndarray
    u: np.ndarray
    vA: np.ndarray
    vB: np.ndarray       # reconstructed follower speed = vA - edot
    xA: np.ndarray
    ehat: np.ndarray | None = None
    time_at_saturation: float = 0.0


def _ode45_refine(sol, refine: int = 4):
    """Mimic MATLAB ode45 default output: Refine=4 interpolated points per accepted step."""
    ts = [sol.t[0]]
    for a, b in zip(sol.t[:-1], sol.t[1:]):
        ts.extend(a + (b - a) * np.arange(1, refine + 1) / refine)
    ts = np.array(ts)
    return ts, sol.sol(ts)


def replay_pid(scn: Scenario, gains: PIDGains, lin: Linearisation, m: float, u_max: float, Tt: float,
               rtol: float = 1e-7, atol: float = 1e-8) -> ReplayResult:
    """CMS HW8.mlx:230-243 (pid_e_ode) integrated with an adaptive Dormand-Prince pair (ode45 equivalent)."""
    kP, kI, kD = gains.kP, gains.kI, gains.kD

    def rhs(t, x):
        _, vA, e, eD, eta = x
        a = scn.accel(t, vA)
        u_uns = kP * e + kD * eD + kI * eta
        u = max(-u_max, min(u_max, u_uns))
        return [vA, a, eD, -(lin.F_L / m) * eD - (lin.G_L / m) * u + a, e + (1 / (Tt * kI)) * (u - u_uns)]

    sol = solve_ivp(rhs, [0, scn.T_end], np.zeros(5), method="RK45", rtol=rtol, atol=atol,
                    max_step=0.1 * scn.T_end, dense_output=True)
    t, X = _ode45_refine(sol)
    xA, vA, e, eD, eta = X
    u = np.clip(kP * e + kD * eD + kI * eta, -u_max, u_max)
    return ReplayResult(t, e, eD, u, vA, vA - eD, xA)


def replay_q2(scn: Scenario, design: LQRDesign, lin_F_L: float, lin_G_L: float, m: float,
              u_min: float, u_max: float, obs_poles, k_aw: float, dt: float = 0.01, T_end: float = 100.0) -> ReplayResult:
    """CMS HW8 Q2.mlx:189-240 (simulate_acc): explicit Euler loop in the source's order of operations."""
    t = np.arange(0.0, T_end + dt / 2, dt)  # MATLAB 0:dt:Tend
    n = len(t)
    K = design.K.ravel()
    Ao, Bo, Co = plant_matrices(lin_F_L, lin_G_L, m)
    L = observer_gain(Ao, Co, obs_poles)
    fl, gl = lin_F_L / m, lin_G_L / m
    x = np.zeros(3)
    xh = np.zeros((2, 1))
    eta, u, vA, d1 = 0.0, 0.0, scn.vA0, 0.0
    E, Eh, ED, U, VA, D1 = (np.zeros(n) for _ in range(6))
    sat = 0.0
    for k in range(n):
        tk = t[k]
        aA = scn.accel(tk, vA)
        vA = vA + aA * dt
        if scn.clamp_leader_speed and vA < 0:
            vA = 0.0
        d1 += vA * dt
        y = x[0]
        xh = xh + dt * (Ao @ xh + Bo * u + L * (y - (Co @ xh).item()))
        u_uns = float(-K @ np.array([y, xh[1, 0], eta]))
        u = min(max(u_uns, u_min), u_max)
        if u >= u_max - 1e-12 or u <= u_min + 1e-12:
            sat += dt
        eta = eta + dt * (y + k_aw * (u - u_uns))
        e, ed = x[0], x[1]
        edd = aA - fl * ed - gl * u
        x[0], x[1], x[2] = e + dt * ed, ed + dt * edd, eta
        E[k], Eh[k], ED[k], U[k], VA[k], D1[k] = x[0], xh[0, 0], x[1], u, vA, d1
    return ReplayResult(t, E, ED, U, VA, VA - ED, D1, Eh, sat)
