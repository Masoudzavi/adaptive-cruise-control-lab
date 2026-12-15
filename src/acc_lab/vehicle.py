"""Follower vehicle: nonlinear longitudinal force model and its linearisation.

Force model (HW8 appendix, as recovered in the MATLAB source):
    F(v, u) = alpha*Tm*u*(1 - beta*(alpha*v/omega_m - 1)^2) - m g Cr sign(v) - 0.5 rho Cd A v^2 - m g sin(theta)
Linearisation at v_lin with u_ref from force balance:  m dv/dt = -F_L (v - v_lin) + G_L (u - u_ref).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .config import load_config, require


@dataclass(frozen=True)
class Linearisation:
    u_ref: float
    F_L: float  # N s/m, positive damping slope
    G_L: float  # N per unit throttle


@dataclass(frozen=True)
class VehicleParams:
    m: float
    g: float
    Cr: float
    rho: float
    Cd: float
    A_fr: float
    Tm: float
    omega_m: float
    beta: float
    alpha: float  # gear ratio of the selected gear
    theta0: float
    v_lin: float

    @classmethod
    def from_config(cls, cfg: dict | None = None) -> "VehicleParams":
        p = (cfg or load_config("vehicle.yaml"))["parameters"]
        r = lambda k: require(p[k], k)  # noqa: E731
        return cls(
            m=r("mass"), g=r("g"), Cr=r("Cr"), rho=r("rho"), Cd=r("Cd"), A_fr=r("A_fr"),
            Tm=r("Tm"), omega_m=r("omega_m"), beta=r("beta"),
            alpha=float(r("gear_ratios")[r("gear_index") - 1]), theta0=r("theta0"), v_lin=r("v_lin"),
        )

    def engine_gain(self, v: float) -> float:
        """dF/du: engine force per unit throttle at speed v."""
        return self.alpha * self.Tm * (1 - self.beta * (self.alpha * v / self.omega_m - 1) ** 2)

    def resistance(self, v: float) -> float:
        return (self.m * self.g * self.Cr * np.sign(v) + 0.5 * self.rho * self.Cd * self.A_fr * v * abs(v)
                + self.m * self.g * np.sin(self.theta0))

    def force(self, v: float, u_total: float, brake_gain: float | None = None) -> float:
        """Net longitudinal force. u_total >= 0 is throttle in [0, 1]; u_total < 0 is brake with force
        brake_gain * u_total (N per unit command; default G_L, see configs/vehicle.yaml actuator block)."""
        if u_total >= 0:
            drive = min(u_total, 1.0) * self.engine_gain(v)
        else:
            if brake_gain is None:
                raise ValueError("brake_gain not given (default is G_L, configs/vehicle.yaml actuator block)")
            drive = u_total * brake_gain
        return drive - self.resistance(v)

    def linearise(self, v: float | None = None) -> Linearisation:
        v = self.v_lin if v is None else v
        Y = self.engine_gain(v)
        u_ref = (self.m * self.g * self.Cr * np.sign(v) + 0.5 * self.rho * self.Cd * self.A_fr * v**2
                 + self.m * self.g * np.sin(self.theta0)) / Y
        X = (-2 * self.alpha**2 / self.omega_m * u_ref * self.Tm * self.beta * (self.alpha / self.omega_m * v - 1)
             - self.rho * self.Cd * self.A_fr * v)
        return Linearisation(u_ref=float(u_ref), F_L=float(-X), G_L=float(Y))

    def top_speed(self, u_total: float = 1.0, v_max: float = 200.0) -> float:
        """Speed where the net force vanishes at constant command u_total (full throttle by default), in the
        selected gear (no shifting in the model). Beyond the engine map: the torque curve is extrapolated."""
        from scipy.optimize import brentq
        f = lambda v: self.force(v, u_total)  # noqa: E731
        if f(self.v_lin) <= 0:
            raise ValueError("no acceleration capability at the linearisation speed")
        return float(brentq(f, self.v_lin, v_max))
