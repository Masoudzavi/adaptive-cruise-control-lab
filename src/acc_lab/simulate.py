"""Level 2/3 simulator: one fixed-step engine shared by every controller (matched study).

State [x_A, v_A, x_B, v_B]; e = x_A - gap - x_B; e_dot = v_A - v_B. Controller output u is the throttle
increment around u_ref (negative = brake). The controller is a zero-order hold over each step; the follower
is integrated with RK4 for the chosen plant model.

Plant models
  "reduced"      v_B' = (F_L/m)(v_A - v_B) + (G_L/m) u          (the source's model; omits the leader-speed term)
  "linear_full"  v_B' = -(F_L/m)(v_B - v_lin) + (G_L/m) u        (correct linearisation, leader-speed term included)
  "nonlinear"    v_B' = F(v_B, u_ref + u)/m, no reverse, brake authority `brake_force_max`, collision geometry
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .scenarios import Scenario
from .vehicle import Linearisation, VehicleParams


@dataclass(frozen=True)
class Plant:
    kind: str
    veh: VehicleParams
    lin: Linearisation
    brake_force_max: float | None = None   # N at u_total = -1; unknown (Q3), required for 'nonlinear' with braking
    vehicle_length: float | None = None    # m; unknown (Q4), collision check only when given
    enforce_no_reverse: bool = True        # linear plants only; the nonlinear plant can never reverse

    def vB_dot(self, vA: float, vB: float, u: float) -> float:
        m, lin = self.veh.m, self.lin
        if self.kind == "reduced":
            return lin.F_L / m * (vA - vB) + lin.G_L / m * u
        if self.kind == "linear_full":
            return -lin.F_L / m * (vB - self.veh.v_lin) + lin.G_L / m * u
        if self.kind == "nonlinear":
            F = self.veh.force(vB, lin.u_ref + u, self.brake_force_max)
            if vB <= 0.0 and F < 0.0:   # standstill: brakes/rolling friction hold the car, no reverse
                return 0.0
            return F / m
        raise ValueError(f"unknown plant kind {self.kind}")


@dataclass
class SimResult:
    t: np.ndarray
    e: np.ndarray
    edot: np.ndarray
    u: np.ndarray
    u_unsat: np.ndarray
    saturated: np.ndarray
    vA: np.ndarray
    vB: np.ndarray
    xA: np.ndarray
    xB: np.ndarray
    dt: float
    collision_time: float | None = None
    extras: dict = field(default_factory=dict)


def simulate(plant: Plant, controller, scn: Scenario, gap: float, dt: float, T_end: float | None = None) -> SimResult:
    if scn.vA0 < 0:
        raise ValueError("negative initial leader speed")
    T = scn.T_end if T_end is None else T_end
    n = int(round(T / dt))
    controller.reset()
    xA, vA, xB, vB = gap, scn.vA0, 0.0, scn.vA0     # e(0) = 0, e_dot(0) = 0 as in the source
    cols = {k: np.zeros(n + 1) for k in ("t", "e", "edot", "u", "u_unsat", "sat", "vA", "vB", "xA", "xB", "eta")}
    collision_time = None

    def log(k, t, u):
        cols["t"][k], cols["e"][k], cols["edot"][k] = t, xA - gap - xB, vA - vB
        cols["u"][k], cols["u_unsat"][k] = u, getattr(controller, "u_unsat", u)
        cols["sat"][k] = float(getattr(controller, "saturated", False))
        cols["eta"][k] = getattr(controller, "eta", 0.0)
        cols["vA"][k], cols["vB"][k], cols["xA"][k], cols["xB"][k] = vA, vB, xA, xB

    u = 0.0
    log(0, 0.0, u)
    last = n
    for k in range(n):
        t = k * dt
        e, edot = xA - gap - xB, vA - vB
        u = controller.update(dt, e, edot)
        a = scn.accel(t, vA)
        # leader: exact for piecewise-constant a, with stop handling when speed would go below zero
        vA0_ = vA
        if scn.clamp_leader_speed and a < 0 and vA + a * dt < 0:
            ts = vA / -a
            xA_new, vA_new = xA + vA * ts / 2, 0.0
        else:
            xA_new, vA_new = xA + vA * dt + 0.5 * a * dt**2, vA + a * dt
        vA_at = lambda tau: vA0_ + (vA_new - vA0_) * tau / dt  # noqa: E731
        # follower RK4 (x_B' = v_B, v_B' = f)
        f = lambda tau, v: plant.vB_dot(vA_at(tau), v, u)  # noqa: E731
        k1 = f(0, vB); k2 = f(dt / 2, vB + dt / 2 * k1); k3 = f(dt / 2, vB + dt / 2 * k2); k4 = f(dt, vB + dt * k3)
        vB_new = vB + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        if (plant.enforce_no_reverse or plant.kind == "nonlinear") and vB_new < 0.0:
            vB_new = 0.0
        xB += dt / 2 * (vB + vB_new)
        xA, vA, vB = xA_new, vA_new, vB_new
        log(k + 1, (k + 1) * dt, u)
        if plant.vehicle_length is not None and xA - xB - plant.vehicle_length <= 0.0:
            collision_time = (k + 1) * dt
            last = k + 1
            break
    sl = slice(0, last + 1)
    return SimResult(cols["t"][sl], cols["e"][sl], cols["edot"][sl], cols["u"][sl], cols["u_unsat"][sl],
                     cols["sat"][sl].astype(bool), cols["vA"][sl], cols["vB"][sl], cols["xA"][sl], cols["xB"][sl],
                     dt, collision_time, {"eta": cols["eta"][sl]})
