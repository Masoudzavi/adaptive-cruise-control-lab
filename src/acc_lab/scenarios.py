"""Leader-vehicle scenarios. Each scenario gives the leader acceleration a_A(t, v_A).

`*_as_written` reproduces the source code exactly (bugs included) for the historical replay.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .config import load_config, require


@dataclass(frozen=True)
class Scenario:
    name: str
    accel: Callable[[float, float], float]  # (t, v_A) -> a_A
    vA0: float
    T_end: float
    clamp_leader_speed: bool  # Q2 script clamps v_A >= 0; the PID script does not
    gap: float | None         # desired spacing L [m] used by the source script; None = not defined (Q2 scripts, open question Q1)
    description: str = ""


def _cfg(cfg):
    return cfg or load_config("scenarios.yaml")


def _g(vcfg=None) -> float:
    return require((vcfg or load_config("vehicle.yaml"))["parameters"]["g"], "g")


def pid_standard(as_written: bool = True, cfg=None, g=None) -> Scenario:
    """Accelerate, cruise, decelerate to rest. as_written=True keeps the overlapping-mask bug (ERRATA E1)."""
    s = _cfg(cfg)["pid_standard"]
    g = g or _g()
    t_acc, t_cr = require(s["t_acc"]), require(s["t_cruise"])
    a_acc, a_dec = g / 3, -g / 3
    t_dec = a_acc * t_acc / (-a_dec)
    t_end = t_acc + t_cr + t_dec + 5
    brake_start = t_acc if as_written else t_acc + t_cr

    def accel(t, vA):
        return (a_acc if t < t_acc else 0.0) + (a_dec if (t >= brake_start and t < t_acc + t_cr + t_dec) else 0.0)

    return Scenario(
        "pid_standard_as_written" if as_written else "pid_standard_intended", accel, 0.0, t_end,
        False, require(s["gap"]),
        "brake mask starts at t_acc (bug)" if as_written else "brake starts after the cruise phase (intended)")


def _three_phase(t1, t2, t3, a_up, a_dn, v_floor):
    """accel on [t1,t2), cruise on [t2,t3), brake from t3 while v > v_floor (state dependent)."""
    def accel(t, vA):
        if t1 <= t < t2:
            return a_up
        if t >= t3 and vA > v_floor:
            return a_dn
        return 0.0
    return accel


def pid_rolling(cfg=None, g=None) -> Scenario:
    """PID 'first situation': brake from t3 until the time t4 computed in the script (open-loop timing)."""
    s = _cfg(cfg)["pid_rolling"]
    g = g or _g()
    t1, t2, t3 = (require(s[k]) for k in ("t1", "t2", "t3"))
    a_up, a_dn, v_target = g / 3, -g / 2, require(s["v_target"])
    v_before = a_up * (t2 - t1)
    t4 = t3 + max(0.0, (v_target - v_before) / a_dn)

    def accel(t, vA):
        return (a_up if t1 <= t < t2 else 0.0) + (a_dn if t3 <= t < t4 else 0.0)
    return Scenario("pid_rolling", accel, 0.0, require(s["horizon"]), False, require(_cfg(cfg)["pid_standard"]["gap"]),
                    "leader starts at rest, peaks at a_up*(t2-t1) m/s (ERRATA E13)")


def pid_stop(cfg=None, g=None) -> Scenario:
    s = _cfg(cfg)["pid_stop"]
    g = g or _g()
    t1, t2, t3 = (require(s[k]) for k in ("t1", "t2", "t3"))
    a_up, a_dn = g / 3, -g / 2
    t_stop = t3 + max(0.0, a_up * (t2 - t1) / abs(a_dn))

    def accel(t, vA):
        return (a_up if t1 <= t < t2 else 0.0) + (a_dn if t3 <= t < t_stop else 0.0)
    return Scenario("pid_stop", accel, 0.0, require(s["horizon"]), False, require(_cfg(cfg)["pid_standard"]["gap"]), "leader brakes to full stop")


def q2_rolling(cfg=None, g=None, T_end=100.0) -> Scenario:
    s = _cfg(cfg)["q2_rolling"]
    g = g or _g()
    a = _three_phase(require(s["t_a"]), require(s["t_b"]), require(s["t_c"]), g / 3, -g / 2, require(s["v_floor"]))
    return Scenario("q2_rolling", a, require(s["vA0"]), T_end, True, None, "Q2 scenario 1, leader speed clamped at 0")


def q2_stop(cfg=None, g=None, T_end=100.0) -> Scenario:
    s = _cfg(cfg)["q2_stop"]
    g = g or _g()
    a = _three_phase(require(s["t_a"]), require(s["t_b"]), require(s["t_c"]), g / 3, -g / 2, 0.0)
    return Scenario("q2_stop", a, require(s["vA0"]), T_end, True, None, "Q2 scenario 2, brake to rest")
