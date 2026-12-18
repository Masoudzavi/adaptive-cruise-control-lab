"""P2 experiments: matched scenario matrix, Gang of Four with margins, robustness studies.

Matched = same plant, sensors (gap only), initial state, limits, leader profile, solver and step for every
controller. Every setting comes from configs/*.yaml (study.yaml holds the labelled assumptions).
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from . import analysis as an
from . import scenarios as S
from .config import load_config, require
from .controllers import (LQRObserverController, PIDController, lqr_design_from_config, pid_gains_from_config)
from .metrics import (iae, min_headway, min_ttc, opposite_peak_after_main, rms, settling_time, standstill_error,
                      t63_like, time_at_saturation, time_at_saturation_masked)
from .observer import Observer
from .simulate import Plant, SimResult, simulate
from .vehicle import VehicleParams

CONTROLLERS = ("pid_obs", "lqr_obs", "pid_radar")
MATCHED = ("pid_obs", "lqr_obs")   # robustness studies use the two matched controllers (gap-only sensing)


@dataclass
class Context:
    veh: VehicleParams
    lin: object
    gains: object
    design: object
    study: dict
    scn_cfg: dict
    veh_cfg: dict

    @classmethod
    def load(cls) -> "Context":
        veh_cfg = load_config("vehicle.yaml")
        veh = VehicleParams.from_config(veh_cfg)
        lin = veh.linearise()
        return cls(veh, lin, pid_gains_from_config(lin, veh.m),
                   lqr_design_from_config(lin.F_L, lin.G_L, veh.m), load_config("study.yaml"),
                   load_config("scenarios.yaml"), veh_cfg)

    # -- study settings
    def m(self, key):
        return require(self.study["matched"][key], key)

    def rb(self, key):
        return require(self.study["robustness"][key], key)

    @property
    def u_lim_source(self):
        """Limits of the increment u as written in the source (Q2): [-1.2, 1.0]. Kept for the historical replay and for reporting."""
        return tuple(self.m("u_limits"))

    @property
    def u_lim(self):
        """Limits of the increment u used by the CORRECTED controllers (levels 2 and 3), consistent with the actuator.

        The plant receives u_total = u_ref + u and its throttle saturates at u_total = 1 (vehicle.force), so the largest increment
        the actuator can realise is 1 - u_ref (0.9364), not the source's 1.0. The controller and its anti-windup must saturate at
        the same value, otherwise the integrator is not unwound while the actuator is already at its ceiling. The lower limit
        (brake) is the source value."""
        lo, hi = self.u_lim_source
        return (lo, min(hi, 1.0 - self.lin.u_ref))

    @property
    def obs_poles(self):
        return self.m("observer_poles")

    @property
    def vehicle_length(self):
        return require(self.scn_cfg["corrected_study"]["vehicle_length"], "vehicle_length")

    @property
    def min_gap(self):
        return require(self.scn_cfg["corrected_study"]["standstill_gap_min"], "standstill_gap_min")

    @property
    def gaps(self):
        c = self.scn_cfg["corrected_study"]
        return {"gap100": require(c["gap_headline"]), "gap15": require(c["gap_second"])}

    @property
    def brake_gain_default(self):
        return require(self.veh_cfg["parameters"].get("brake_gain_default") or self.veh_cfg["actuator"]["brake_gain_default"])


def make_controller(name: str, ctx: Context):
    lo, hi = ctx.u_lim
    obs = lambda: Observer(ctx.lin.F_L, ctx.lin.G_L, ctx.veh.m, ctx.obs_poles)  # noqa: E731
    if name == "pid_obs":
        return PIDController(ctx.gains, lo, hi, ctx.m("pid_Tt"), rate_source="observer", observer=obs())
    if name == "pid_radar":
        return PIDController(ctx.gains, lo, hi, ctx.m("pid_Tt"), rate_source="measured")
    if name == "lqr_obs":
        return LQRObserverController(ctx.design, obs(), lo, hi, ctx.m("lqr_k_aw"))
    raise ValueError(name)


def make_plant(kind: str, ctx: Context, mass_scale=1.0, drag_scale=1.0, brake_gain=None) -> Plant:
    veh = replace(ctx.veh, m=ctx.veh.m * mass_scale, Cd=ctx.veh.Cd * drag_scale)
    bg = ctx.brake_gain_default if brake_gain is None else brake_gain
    return Plant(kind, veh, ctx.lin, brake_gain=bg, vehicle_length=ctx.vehicle_length, min_gap=ctx.min_gap)


def matrix_scenarios(ctx: Context) -> dict:
    """name -> (scenario, label). Source-style profiles keep their original (unrealistic) speeds, labelled so."""
    sc = {
        "src_standard": (S.with_clamp(S.pid_standard(as_written=False)), "source-style, intended profile (leader peak 32.7 m/s)"),
        "src_rolling": (S.with_clamp(S.pid_rolling()), "source-style PID rolling (leader peak 81.75 m/s, unrealistic)"),
        "src_stop": (S.with_clamp(S.pid_stop()), "source-style PID stop (leader peak 81.75 m/s, unrealistic)"),
        "q2_rolling": (S.q2_rolling(), "source-style Q2 rolling (leader peak 101.75 m/s, unrealistic)"),
        "q2_stop": (S.q2_stop(), "source-style Q2 stop (leader peak 81.75 m/s, unrealistic)"),
        "realistic_rolling": (S.realistic("rolling"), "realistic: 20->30 m/s, brake -3 m/s^2 to 20 m/s (assumed)"),
        "realistic_stop": (S.realistic("stop"), "realistic: 20->30 m/s, brake -3 m/s^2 to rest (assumed)"),
    }
    return sc


def metrics(res: SimResult, scn, standstill_speed: float | None = None) -> dict:
    ctx = Context.load()
    if standstill_speed is None:
        standstill_speed = ctx.m("standstill_speed")
    band = ctx.m("settling_band_m")
    ttc, ttc_frac = min_ttc(res.bumper_gap, res.vB, res.vA) if res.bumper_gap is not None else (float("nan"), 0.0)
    ph = scn.phases
    gap = res.bumper_gap
    tail = res.t >= res.t[-1] - 5.0
    out = {
        "iae_m_s": iae(res.t, res.e),
        "max_abs_e_m": float(np.max(np.abs(res.e))),
        "final_abs_e_m": float(np.mean(np.abs(res.e[tail]))),
        "peak_abs_u": float(np.max(np.abs(res.u))),
        "time_at_saturation_s": time_at_saturation(res.t, res.saturated),
        # the same, split by whether the follower is moving (> standstill_speed): braking at a limit while standing still is not control effort
        "time_at_saturation_moving_s": time_at_saturation_masked(res.t, res.saturated, res.vB > standstill_speed),
        "time_at_saturation_standing_s": time_at_saturation_masked(res.t, res.saturated, res.vB <= standstill_speed),
        "follower_min_speed_mps": float(res.vB.min()),
        "follower_max_speed_mps": float(res.vB.max()),
        "leader_max_speed_mps": float(res.vA.max()),
        "peak_decel_mps2": float(-res.extras["aB"].min()),
        "peak_accel_mps2": float(res.extras["aB"].max()),
        "min_bumper_gap_m": float(gap.min()) if gap is not None else float("nan"),
        "collision": res.collision_time is not None,
        "collision_time_s": res.collision_time if res.collision_time is not None else float("nan"),
        "close_gap_flag": res.close_time is not None,
        "close_gap_time_s": res.close_time if res.close_time is not None else float("nan"),
        "sim_end_s": float(res.t[-1]),
        # --- P3C fair-comparison metrics (definitions in acc_lab/metrics.py and docs/METRICS.md)
        "duration_s": float(res.t[-1] - res.t[0]),
        "termination_reason": "collision" if res.collision_time is not None else "horizon",
        "rms_e_m": rms(res.t, res.e),
        "peak_pos_e_m": float(max(res.e.max(), 0.0)), "peak_neg_e_m": float(min(res.e.min(), 0.0)),
        "standstill_error_m": standstill_error(res.t, res.e, res.vB, standstill_speed),
        "min_ttc_s": ttc, "ttc_defined_fraction": ttc_frac,
        "min_headway_s": min_headway(res.bumper_gap, res.vB, standstill_speed) if res.bumper_gap is not None else float("nan"),
        "peak_pos_e_brake_phase_m": float("nan"), "overshoot_brake_phase_m": float("nan"),
        "settling_time_brake_phase_s": float("nan"), "t63_brake_phase_s": float("nan"),
        "peak_abs_e_accel_phase_m": float("nan"),
    }
    if ph is not None:       # realistic profiles only: phase-specific measures (accelerate, cruise, brake)
        t0, t1, tb = ph
        m_acc = (res.t >= t0) & (res.t < tb)
        m = {"peak_abs_e_accel_phase_m": float(np.max(np.abs(res.e[m_acc]))) if m_acc.any() else float("nan")}
        if res.t[-1] > tb:
            seg = res.t >= tb
            m.update({"peak_pos_e_brake_phase_m": float(max(res.e[seg].max(), 0.0)),
                      "overshoot_brake_phase_m": opposite_peak_after_main(res.t, res.e, tb),
                      "settling_time_brake_phase_s": settling_time(res.t, res.e, tb, band),
                      "t63_brake_phase_s": t63_like(res.t, res.e, tb)})
        out.update(m)
    return out


def run_matrix_case(job: dict):
    ctx = Context.load()
    scn, _ = matrix_scenarios(ctx)[job["scenario"]]
    plant = make_plant(job["plant"], ctx)
    res = simulate(plant, make_controller(job["controller"], ctx), scn, ctx.gaps[job["gap"]], ctx.m("dt"))
    row = {**{k: job[k] for k in ("plant", "scenario", "gap", "controller")}, "gap_m": ctx.gaps[job["gap"]], **metrics(res, scn)}
    step = int(round(ctx.m("timeseries_decimation") / res.dt))
    ts = {k: getattr(res, k)[::step] for k in ("t", "e", "edot", "u", "vA", "vB")}
    ts["bumper_gap"] = res.bumper_gap[::step]
    ts["run_id"] = "|".join(job[k] for k in ("plant", "scenario", "gap", "controller"))
    return row, ts


def matrix_jobs(ctx: Context):
    return [{"plant": p, "scenario": s, "gap": g, "controller": c}
            for p in ("linear_full", "nonlinear") for s in matrix_scenarios(ctx)
            for g in ctx.gaps for c in CONTROLLERS]


def robustness_cases(ctx: Context) -> list[dict]:
    """Each case: category, parameter name, value, and the keyword overrides (plant/sim)."""
    cases = [{"category": "nominal", "param": "-", "value": 0.0, "kw": {}, "seed": 0}]
    for v in ctx.rb("mass_scale"):
        cases.append({"category": "mass", "param": "mass_scale", "value": v, "kw": {"mass_scale": v}, "seed": 0})
    for v in ctx.rb("drag_scale"):
        cases.append({"category": "drag", "param": "Cd_scale", "value": v, "kw": {"drag_scale": v}, "seed": 0})
    for sg in ctx.rb("noise_sigma_m"):
        for seed in range(ctx.rb("noise_seeds")):
            cases.append({"category": "noise", "param": "gap_sigma_m", "value": sg, "kw": {"sensor_sigma": sg, "seed": seed}, "seed": seed})
    for v in ctx.rb("sensor_delay_s"):
        cases.append({"category": "sensor_delay", "param": "delay_s", "value": v, "kw": {"sensor_delay": v}, "seed": 0})
    for v in ctx.rb("actuator_delay_s"):
        cases.append({"category": "actuator_delay", "param": "delay_s", "value": v, "kw": {"actuator_delay": v}, "seed": 0})
    for v in ctx.rb("brake_scale"):
        cases.append({"category": "braking", "param": "brake_gain_scale", "value": v, "kw": {"brake_scale": v}, "seed": 0})
    # report-derived insufficient braking: brake force -760 N*m / 0.32 m = -2375 N at the lowest command (assumed radius)
    f_lim = -require(ctx.veh_cfg["actuator"]["insufficient_braking_force"])
    u_full = -(ctx.lin.u_ref + ctx.u_lim[0])   # |u_total| at the lowest command (u_total = u_ref + u_min < 0)
    cases.append({"category": "braking", "param": "report_760Nm_over_0.32m", "value": f_lim / u_full / ctx.brake_gain_default,
                  "kw": {"brake_scale": f_lim / u_full / ctx.brake_gain_default}, "seed": 0})
    return cases


def robustness_jobs(ctx: Context):
    jobs = []
    for case in robustness_cases(ctx):
        for scen in ("realistic_rolling", "realistic_stop"):
            for gap in ctx.gaps:
                for c in MATCHED:
                    jobs.append({"case": case, "scenario": scen, "gap": gap, "controller": c})
    return jobs


def run_robustness_case(job: dict):
    ctx = Context.load()
    case, kw = job["case"], dict(job["case"]["kw"])
    brake_scale = kw.pop("brake_scale", 1.0)
    plant = make_plant("nonlinear", ctx, mass_scale=kw.pop("mass_scale", 1.0), drag_scale=kw.pop("drag_scale", 1.0),
                       brake_gain=ctx.brake_gain_default * brake_scale)
    scn, _ = matrix_scenarios(ctx)[job["scenario"]]
    res = simulate(plant, make_controller(job["controller"], ctx), scn, ctx.gaps[job["gap"]], ctx.m("dt"),
                   T_end=ctx.rb("horizon"), **kw)
    return {"category": case["category"], "param": case["param"], "value": case["value"], "seed": case["seed"],
            "scenario": job["scenario"], "gap": job["gap"], "gap_m": ctx.gaps[job["gap"]],
            "controller": job["controller"], **metrics(res, scn)}


def gang_of_four(ctx: Context):
    """Correct-sign loops for the three controllers; returns (frequency table rows, margins dict)."""
    lin, m = ctx.lin, ctx.veh.m
    P = an.plant_tf(lin.F_L, lin.G_L, m)
    ctrls = {
        "pid_ideal_rate": an.pid_tf(ctx.gains),
        "pid_obs": an.pid_observer_controller(ctx.gains, lin.F_L, lin.G_L, m, ctx.obs_poles),
        "lqr_obs": an.lqr_observer_controller(ctx.design, lin.F_L, lin.G_L, m, ctx.obs_poles),
    }
    w = np.logspace(-2, 2, 600)
    rows, margins = [], {}
    for name, C in ctrls.items():
        g = an.gang_of_four(P, C)
        resp = {k: np.asarray(g[k](1j * w)).squeeze() for k in ("S", "T", "PS", "CS")}
        for i, wi in enumerate(w):
            rows.append({"controller": name, "omega_rad_s": wi,
                         **{f"abs_{k}": float(abs(v[i])) for k, v in resp.items()}})
        mm = an.peaks_and_margins(g["L"])
        poles = an.closed_loop_poles(P, C)
        margins[name] = {**mm, "delay_margin_s": an.delay_margin(g["L"]),
                         "max_real_closed_loop_pole": float(np.max(poles.real)),
                         "peak_abs_CS": float(np.max(np.abs(resp["CS"]))), "peak_abs_PS": float(np.max(np.abs(resp["PS"]))),
                         "crossover_w_gc_rad_s": mm["w_gc"]}
    return rows, margins


def top_speed_check(ctx: Context, matrix_rows: list[dict]) -> dict:
    """Derived top speed of the nonlinear plant at full throttle and how the source-style profiles exceed it."""
    veh = ctx.veh
    v_top = veh.top_speed(1.0)
    profiles = {}
    for r in matrix_rows:
        if r["plant"] == "nonlinear" and r["gap"] == "gap100" and r["controller"] == "lqr_obs":
            profiles[r["scenario"]] = {"leader_max_speed_mps": r["leader_max_speed_mps"],
                                       "follower_max_speed_mps": r["follower_max_speed_mps"],
                                       "max_abs_e_m": r["max_abs_e_m"],
                                       "leader_exceeds_top_speed": r["leader_max_speed_mps"] > v_top}
    return {"gear_ratio_alpha": veh.alpha, "throttle_total": 1.0, "top_speed_mps": v_top,
            "net_force_at_40_mps_N": veh.force(40.0, 1.0), "net_force_at_42_mps_N": veh.force(42.0, 1.0),
            "engine_speed_at_top_rad_s": veh.alpha * v_top, "engine_map_peak_rad_s": veh.omega_m,
            "note": "2nd gear only (no shifting); torque curve extrapolated far beyond omega_m; speed limit is the force balance, not a gearbox model",
            "profiles": profiles}
