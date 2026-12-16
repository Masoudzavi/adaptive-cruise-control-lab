"""Level 2/3 simulator: one fixed-step engine shared by every controller (matched study).

State [x_A, v_A, x_B, v_B]; e = x_A - gap - x_B; e_dot = v_A - v_B. Controller output u is the throttle
increment around u_ref (negative = brake). The controller is a zero-order hold over each step; the follower
is integrated with RK4 for the chosen plant model.

Plant models
  "reduced"      v_B' = (F_L/m)(v_A - v_B) + (G_L/m) u          (the source's model; omits the leader-speed term)
  "linear_full"  v_B' = -(F_L/m)(v_B - v_lin) + (G_L/m) u        (correct linearisation, leader-speed term included)
  "nonlinear"    v_B' = F(v_B, u_ref + u)/m, no reverse, brake force brake_gain*u_total, collision geometry

Sensor/actuator imperfections (robustness studies): gap noise (Gaussian, seeded), gap-measurement delay,
actuator delay. By default the observer inside a controller is fed the commanded (undelayed) input; with
observer_input="applied" it is fed the input that actually reached the plant (delayed). Only the commanded
variant makes sensor delay and actuator delay coincide (see docs/ANALYSIS_NOTES.md).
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
    lin: Linearisation                      # nominal linearisation used for u_ref and the linear plants
    brake_gain: float | None = None         # N per unit command for u_total < 0 (default G_L, see configs)
    vehicle_length: float | None = None     # m (assumed 4.5, configs/scenarios.yaml); collision check only when given
    min_gap: float | None = None            # m (assumed 2.0); a separate flag, not a collision
    enforce_no_reverse: bool = True         # linear plants only; the nonlinear plant can never reverse

    def vB_dot(self, vA: float, vB: float, u: float) -> float:
        m, lin = self.veh.m, self.lin
        if self.kind == "reduced":
            return lin.F_L / m * (vA - vB) + lin.G_L / m * u
        if self.kind == "linear_full":
            return -lin.F_L / m * (vB - self.veh.v_lin) + lin.G_L / m * u
        if self.kind == "nonlinear":
            F = self.veh.force(vB, lin.u_ref + u, self.brake_gain)
            if vB <= 0.0 and F < 0.0:   # standstill: brakes/rolling friction hold the car, no reverse
                return 0.0
            return F / m
        raise ValueError(f"unknown plant kind {self.kind}")


@dataclass
class SimResult:
    t: np.ndarray
    e: np.ndarray
    edot: np.ndarray
    u: np.ndarray            # input actually applied to the plant
    u_unsat: np.ndarray
    saturated: np.ndarray
    vA: np.ndarray
    vB: np.ndarray
    xA: np.ndarray
    xB: np.ndarray
    dt: float
    collision_time: float | None = None
    extras: dict = field(default_factory=dict)

    @property
    def bumper_gap(self) -> np.ndarray | None:
        return self.extras.get("bumper_gap")

    @property
    def close_time(self) -> float | None:
        return self.extras.get("close_time")


def simulate(plant: Plant, controller, scn: Scenario, gap: float, dt: float, T_end: float | None = None,
             sensor_sigma: float = 0.0, seed: int = 0, sensor_delay: float = 0.0,
             actuator_delay: float = 0.0, observer_input: str = "commanded") -> SimResult:
    if scn.vA0 < 0:
        raise ValueError("negative initial leader speed")
    T = scn.T_end if T_end is None else T_end
    n = int(round(T / dt))
    ds, da = int(round(sensor_delay / dt)), int(round(actuator_delay / dt))
    rng = np.random.default_rng(seed)
    controller.reset()
    xA, vA, xB, vB = gap, scn.vA0, 0.0, scn.vA0     # e(0) = 0, e_dot(0) = 0 as in the source
    names = ("t", "e", "edot", "u", "u_unsat", "u_cmd", "sat", "vA", "vB", "xA", "xB", "eta", "aB", "bumper_gap")
    cols = {k: np.zeros(n + 1) for k in names}
    e_hist, ed_hist, u_cmd = [0.0], [0.0], []
    collision_time, close_time = None, None
    u_prev_applied = 0.0
    if observer_input not in ("commanded", "applied"):
        raise ValueError(observer_input)
    L = plant.vehicle_length

    def log(k, t, u, uc=0.0):
        cols["t"][k], cols["e"][k], cols["edot"][k] = t, xA - gap - xB, vA - vB
        # u = increment the plant received (after actuator delay); u_cmd = limited command of the controller at the update that
        # produced it (undelayed); u_unsat = the controller's unsaturated request at that same update; sat = u_cmd != u_unsat
        cols["u"][k], cols["u_unsat"][k], cols["u_cmd"][k] = u, getattr(controller, "u_unsat", u), uc
        cols["sat"][k] = float(getattr(controller, "saturated", False))
        cols["eta"][k] = getattr(controller, "eta", 0.0)
        cols["vA"][k], cols["vB"][k], cols["xA"][k], cols["xB"][k] = vA, vB, xA, xB
        cols["bumper_gap"][k] = xA - xB - (L or 0.0)

    log(0, 0.0, 0.0)
    last = n
    for k in range(n):
        t = k * dt
        e_true, ed_true = xA - gap - xB, vA - vB
        e_meas = e_hist[max(0, len(e_hist) - 1 - ds)] + (sensor_sigma * rng.normal() if sensor_sigma else 0.0)
        ed_meas = ed_hist[max(0, len(ed_hist) - 1 - ds)]
        if observer_input == "applied" and k > 0:
            controller.u = u_prev_applied          # the observer will integrate the input the plant actually received
        u_cmd.append(controller.update(dt, e_meas, ed_meas))
        u = u_cmd[k - da] if k - da >= 0 else 0.0
        u_prev_applied = u
        a = scn.accel(t, vA)
        vA0_ = vA
        v_lo = scn.v_min if scn.v_min is not None else (0.0 if scn.clamp_leader_speed else None)
        v_hi = scn.v_max
        bound = None
        if a < 0 and v_lo is not None and vA + a * dt < v_lo:
            bound = v_lo
        elif a > 0 and v_hi is not None and vA + a * dt > v_hi:
            bound = v_hi
        if bound is not None:                       # leader reaches its speed bound inside this step
            ts = max(0.0, (bound - vA) / a)
            xA_new, vA_new = xA + vA * ts + 0.5 * a * ts**2 + bound * (dt - ts), bound
        else:
            xA_new, vA_new = xA + vA * dt + 0.5 * a * dt**2, vA + a * dt
        vA_at = lambda tau: vA0_ + (vA_new - vA0_) * tau / dt  # noqa: E731
        f = lambda tau, v: plant.vB_dot(vA_at(tau), v, u)  # noqa: E731
        k1 = f(0, vB); k2 = f(dt / 2, vB + dt / 2 * k1); k3 = f(dt / 2, vB + dt / 2 * k2); k4 = f(dt, vB + dt * k3)
        vB_new = vB + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        if (plant.enforce_no_reverse or plant.kind == "nonlinear") and vB_new < 0.0:
            vB_new = 0.0
        cols["aB"][k + 1] = (vB_new - vB) / dt
        xB += dt / 2 * (vB + vB_new)
        xA, vA, vB = xA_new, vA_new, vB_new
        e_hist.append(xA - gap - xB); ed_hist.append(vA - vB)
        log(k + 1, (k + 1) * dt, u, u_cmd[k])
        if L is not None:
            g_now = xA - xB - L
            if plant.min_gap is not None and close_time is None and g_now < plant.min_gap:
                close_time = (k + 1) * dt
            if g_now <= 0.0:
                collision_time, last = (k + 1) * dt, k + 1
                break
    sl = slice(0, last + 1)
    extras = {"eta": cols["eta"][sl], "aB": cols["aB"][sl], "close_time": close_time, "u_cmd": cols["u_cmd"][sl]}
    if L is not None:
        extras["bumper_gap"] = cols["bumper_gap"][sl]
    return SimResult(cols["t"][sl], cols["e"][sl], cols["edot"][sl], cols["u"][sl], cols["u_unsat"][sl],
                     cols["sat"][sl].astype(bool), cols["vA"][sl], cols["vB"][sl], cols["xA"][sl], cols["xB"][sl],
                     dt, collision_time, extras)
