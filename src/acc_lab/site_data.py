"""Generate the data files the website reads (site/data/*). Every number on the site comes from here.

Nothing is typed by hand: runs are re-simulated with the same code and settings as results/ (tests compare the
re-simulated metrics with results/*.csv), positions are exported so the browser never integrates anything.
"""
from __future__ import annotations

import json
import re
import pathlib
import subprocess

import numpy as np

from . import experiments as ex
from . import scenarios as S
from .replay import replay_pid
from .simulate import SimResult, simulate

DT_OUT = 0.2   # output sampling of exported time series [s]; the browser interpolates linearly
CONTROLLER_LABELS = {
    "pid_obs": "PID (gap only, observer rate)",
    "lqr_obs": "LQR + observer (gap only)",
    "pid_radar": "PID (radar rate, reference only)",
}
PLANT_LABELS = {
    "linear_full": "Level 2: corrected linear model (valid near 20 m/s only)",
    "nonlinear": "Level 3: nonlinear extension",
}
UNREALISTIC = ("src_rolling", "src_stop", "q2_rolling", "q2_stop")


def _r(a, nd=4):
    return [round(float(x), nd) for x in a]


def _export_index(res: SimResult, step: int) -> np.ndarray:
    """Every `step`-th sample PLUS the exact terminal sample (the collision sample when the run ended early)."""
    n = len(res.t)
    ix = list(range(0, n, step))
    if ix[-1] != n - 1:
        ix.append(n - 1)
    return np.array(ix)


def _series(res: SimResult, step: int) -> dict:
    """Per-controller series on the controller's OWN time vector, ending at its terminal sample.

    `end` is the terminal event: reason 'collision' (simulation terminated, no later motion exists) or 'horizon'.
    xA and vA are the leader's values at the same times so each controller row is self-contained."""
    ix = _export_index(res, step)
    end = {"time_s": round(float(res.t[-1]), 4), "reason": "collision" if res.collision_time is not None else "horizon",
           "bumper_gap_m": round(float(res.bumper_gap[-1]), 4), "follower_speed_mps": round(float(res.vB[-1]), 4),
           "leader_speed_mps": round(float(res.vA[-1]), 4), "sample_index": int(len(res.t) - 1)}
    return {"t": _r(res.t[ix], 3), "e": _r(res.e[ix]), "u": _r(res.u[ix]), "vB": _r(res.vB[ix]), "xB": _r(res.xB[ix], 3),
            "bumper_gap": _r(res.bumper_gap[ix], 3), "xA": _r(res.xA[ix], 3), "vA": _r(res.vA[ix]), "end": end}


def _chain(res: SimResult, plant) -> dict:
    """The actuator chain of one run, on the exported grid (documented in docs/ACTUATOR_CHAIN.md). All increments are relative to u_ref.

    u_req      controller's unsaturated request                                  (SimResult.u_unsat)
    u_cmd      after the controller's own limits [-1.2, 1 - u_ref]                (SimResult.u_cmd; before any actuator delay)
    u_applied  increment the plant received = u_cmd delayed by the actuator delay (SimResult.u; equal to u_cmd when the delay is 0)
    u_total    u_ref + u_applied, the total command in plant units (throttle > 0, brake < 0)
    u_real     realised total command: throttle capped at 1 (nonlinear plant); the linear plants have no cap
    F_act_N    actuator force: throttle min(u_real,1) * engine_gain(v), brake u_real * brake_gain (nonlinear plant only)
    F_net_N    net force on the follower = m * a_B realised by the simulator (includes the standstill hold and the no-reverse clamp)
    The observer is fed the COMMANDED u_cmd by default (observer_input='commanded'); the delayed u_applied only with observer_input='applied'."""
    veh, lin = plant.veh, plant.lin
    u_total = lin.u_ref + res.u
    out = {"u_req": res.u_unsat, "u_cmd": res.extras["u_cmd"], "u_applied": res.u, "u_total": u_total,
           "F_net_N": veh.m * res.extras["aB"]}
    if plant.kind == "nonlinear":
        u_real = np.minimum(u_total, 1.0)
        out["u_real"] = u_real
        out["F_act_N"] = np.array([(ur * veh.engine_gain(v) if ur >= 0 else ur * plant.brake_gain) for ur, v in zip(u_real, res.vB)])
    return out


def _step(ctx: ex.Context, res: SimResult) -> int:
    step = int(round(DT_OUT / res.dt))
    if abs(step * res.dt - DT_OUT) > 1e-9:
        raise ValueError("DT_OUT is not a multiple of dt")
    return step


def _git_commit(root: pathlib.Path) -> tuple[str, bool]:
    def run(*a):
        return subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, check=True).stdout.strip()
    return run("rev-parse", "HEAD"), bool(run("status", "--porcelain", "--", ".", ":!site/data", ":!results", ":!docs/generated"))


def run_case(ctx: ex.Context, plant_kind: str, scenario: str, gap: str, controller: str, *, mass_scale=1.0,
             drag_scale=1.0, brake_scale=1.0, T_end=None, dt=None, **sim_kw) -> tuple[SimResult, dict]:
    scn, _ = ex.matrix_scenarios(ctx)[scenario]
    plant = ex.make_plant(plant_kind, ctx, mass_scale=mass_scale, drag_scale=drag_scale,
                          brake_gain=ctx.brake_gain_default * brake_scale)
    res = simulate(plant, ex.make_controller(controller, ctx), scn, ctx.gaps[gap], ctx.m("dt") if dt is None else dt, T_end=T_end, **sim_kw)
    return res, ex.metrics(res, scn)


def _clean(m: dict) -> dict:
    out = {}
    for k, v in m.items():
        if isinstance(v, float) and not np.isfinite(v):
            v = None
        out[k] = round(v, 5) if isinstance(v, float) else v
    return out


# ------------------------------------------------------------------------------------------------ Lab runs
def build_lab(ctx: ex.Context, out: pathlib.Path) -> dict:
    scenarios = ex.matrix_scenarios(ctx)
    runs_dir = out / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    index_runs = []
    for plant in ("linear_full", "nonlinear"):
        for scen, (scn, label) in scenarios.items():
            for gap, gap_m in ctx.gaps.items():
                ctrls, longest = {}, None
                for c in ex.CONTROLLERS:
                    res, met = run_case(ctx, plant, scen, gap, c)
                    step = _step(ctx, res)
                    if longest is None or len(res.t) > len(longest[0].t):
                        longest = (res, step)
                    ch = _chain(res, ex.make_plant(plant, ctx))
                    ix = _export_index(res, step)
                    ctrls[c] = {**_series(res, step), "chain": {k: _r(v[ix], 3 if k.endswith("_N") else 4) for k, v in ch.items()}, "metrics": _clean(met)}
                lres, lstep = longest        # the leader does not depend on the follower: take it from the longest run
                t_ref = lres.t[::lstep]
                leader = {"vA": _r(lres.vA[::lstep]), "xA": _r(lres.xA[::lstep], 3)}
                rid = f"{plant}__{scen}__{gap}"
                body = {"id": rid, "plant": plant, "scenario": scen, "gap": gap, "gap_m": gap_m,
                        "scenario_label": label, "t": _r(t_ref, 3), "leader": leader, "controllers": ctrls}
                (runs_dir / f"{rid}.json").write_text(json.dumps(body, separators=(",", ":")), encoding="utf8")
                index_runs.append({"id": rid, "plant": plant, "scenario": scen, "gap": gap, "gap_m": gap_m,
                                   "unrealistic": scen in UNREALISTIC,
                                   "t_end": float(t_ref[-1])})
    index = {
        "dt_out_s": DT_OUT, "vehicle_length_m": ctx.vehicle_length, "min_gap_m": ctx.min_gap,
        "u_limits": list(ctx.u_lim), "standstill_speed_mps": ctx.m("standstill_speed"), "top_speed_mps": round(ctx.veh.top_speed(1.0), 3),
        "plants": PLANT_LABELS, "controllers": CONTROLLER_LABELS,
        "scenarios": {k: v[1] for k, v in scenarios.items()},
        "gaps": ctx.gaps, "runs": index_runs,
        "geometry": "xB = follower front bumper, xA = leader front bumper, bumper gap = xA - vehicle_length - xB",
    }
    (runs_dir / "index.json").write_text(json.dumps(index, indent=1), encoding="utf8")
    return index


# ------------------------------------------------------------------------------------------------ what-if grid
def whatif_states(ctx: ex.Context) -> dict:
    """The discrete slider positions, taken from the existing robustness grids (study.yaml) plus the report case."""
    rep = [c for c in ex.robustness_cases(ctx) if c["param"].startswith("report_")][0]
    return {
        "brake_scale": sorted({1.0, *map(float, ctx.rb("brake_scale")), round(rep["value"], 4)}, reverse=True),
        "loop_delay_s": [0.0, *map(float, ctx.rb("actuator_delay_s"))],
        "noise_sigma_m": [0.0, *map(float, ctx.rb("noise_sigma_m"))],
        "report_brake_scale": round(rep["value"], 4),
    }


def build_whatif(ctx: ex.Context, out: pathlib.Path, scenario="realistic_stop", gap="gap15") -> dict:
    states = whatif_states(ctx)
    keys = [("brake_scale", "brake_scale"), ("loop_delay_s", "actuator_delay"), ("noise_sigma_m", "sensor_sigma")]
    variants = []
    t_ref = leader = None
    for param, kw in keys:
        for val in states[param]:
            nominal = (val == (1.0 if param == "brake_scale" else 0.0))
            if nominal and param != "brake_scale":
                continue
            entry = {"param": param, "value": val, "controllers": {}}
            for c in ex.MATCHED:
                kwargs = {"brake_scale": val} if kw == "brake_scale" else {kw: val}
                if kw == "sensor_sigma":
                    kwargs["seed"] = 0
                res, met = run_case(ctx, "nonlinear", scenario, gap, c, T_end=ctx.rb("horizon"), **kwargs)
                step = _step(ctx, res)
                if leader is None:
                    assert res.collision_time is None, "the first (nominal) what-if run must be complete: it carries the leader"
                    t_ref = res.t[::step]
                    leader = {"vA": _r(res.vA[::step]), "xA": _r(res.xA[::step], 3)}
                entry["controllers"][c] = {**_series(res, step), "metrics": _clean(met)}
            variants.append(entry)
    body = {"scenario": scenario, "gap": gap, "gap_m": ctx.gaps[gap], "plant": "nonlinear", "states": states,
            "noise_seed_shown": 0, "t": _r(t_ref, 3), "leader": leader, "variants": variants,
            "note": "Precomputed from the same simulator as results/. One parameter changes at a time; the others stay nominal."}
    (out / "whatif.json").write_text(json.dumps(body, separators=(",", ":")), encoding="utf8")
    return body


# ------------------------------------------------------------------------------------------------ findings
def brake_threshold(ctx: ex.Context, controller: str, scenario="realistic_stop", gap="gap15", lo=0.0, hi=1.0, tol=5e-4, dt=None):
    """Largest brake-gain scale (fraction of the default G_L) at which the run still collides, by bisection.

    Assumes monotonic behaviour on [lo, hi] (collision at lo, none at hi), checked at the ends and on the stored grid.
    """
    def collides(s):
        kw = {} if dt is None else {"dt": dt}
        return run_case(ctx, "nonlinear", scenario, gap, controller, brake_scale=s, T_end=ctx.rb("horizon"), **kw)[1]["collision"]
    if not collides(max(lo, 0.05)) or collides(hi):
        raise ValueError("bisection bracket invalid: need collision at the low end and none at the high end")
    a, b = max(lo, 0.05), hi
    w0, n = b - a, 0
    while b - a > tol:
        mid = 0.5 * (a + b)
        a, b = (mid, b) if collides(mid) else (a, mid)
        n += 1
    return {"collides_up_to": a, "no_collision_from": b, "tolerance": tol, "initial_width": w0, "halvings": n}


def lowest_command_forces(ctx: ex.Context) -> dict:
    """Forces at the lowest allowed command, all derived from G_L, u_ref and the limits (never typed): the brake ACTUATOR force, the
    resistance at the linearisation speed and the NET force (actuator minus resistance, negative = decelerating)."""
    G, ur, lo = ctx.lin.G_L, ctx.lin.u_ref, ctx.u_lim[0]
    return {"actuator_N": G * (ur + lo), "resistance_N": G * ur, "net_N": G * (ur + lo) - G * ur}


def brake_command_for_half_g(ctx: ex.Context) -> float:
    """u_min needed to decelerate at g/2: -(g/2) / (G_L / m). The configs value is checked against this by a test."""
    return -(ctx.veh.g / 2.0) / (ctx.lin.G_L / ctx.veh.m)


def threshold_text(thr: dict, forces: dict) -> str:
    """The one sentence used on the site and in results/summary.md."""
    parts = []
    for c, label in (("pid_obs", "PID"), ("lqr_obs", "LQR + observer")):
        b = thr[c]
        parts.append(f"{label}: collides at brake-gain scale {b['collides_up_to']:.4f}, no collision at {b['no_collision_from']:.4f}")
    return ("Collision threshold (realistic stop, 15 m spacing, nonlinear plant, bisection bracket of width "
            f"{thr['pid_obs']['tolerance']:g}; scale 1 = default brake gain: brake actuator force {forces['actuator_N']:.0f} N at the lowest command, which is {forces['net_N']:.0f} N net at the linearisation speed after the {forces['resistance_N']:.0f} N of resistance). " + "; ".join(parts) + ".")


def build_findings(ctx: ex.Context, out: pathlib.Path, results_dir: pathlib.Path) -> dict:
    import csv
    rows = list(csv.DictReader(open(results_dir / "matrix_summary.csv", encoding="utf8")))
    pick = {r["controller"]: r for r in rows if r["plant"] == "nonlinear" and r["scenario"] == "realistic_stop" and r["gap"] == "gap15"}
    f1 = {c: {k: float(pick[c][k]) for k in ("min_bumper_gap_m", "max_abs_e_m", "iae_m_s", "peak_decel_mps2")} for c in ex.MATCHED}
    f1["collision"] = {c: pick[c]["collision"] == "True" for c in ex.MATCHED}
    f1["note"] = "nonlinear plant, realistic stop, 15 m desired gap, default brake gain, no noise or delay"
    thr = {c: brake_threshold(ctx, c) for c in ex.MATCHED}   # same bisection as the verification (one canonical bracket)
    f2 = {"per_controller": thr, "scenario": "realistic_stop", "gap_m": ctx.gaps["gap15"], "text": threshold_text(thr, lowest_command_forces(ctx)),
          "forces_at_lowest_command": lowest_command_forces(ctx),
          "note": "bisection on the brake-gain scale (1 = default G_L; the forces at the lowest command are in forces_at_lowest_command); "
                  "below the first value the run collides, from the second value it does not"}
    # historical replay: the PID standard profile as written (errata E1)
    from .controllers import pid_gains_from_config
    gains = pid_gains_from_config(ctx.lin, ctx.veh.m)
    r = replay_pid(S.pid_standard(True), gains, ctx.lin, ctx.veh.m, 1.2, 0.1)
    step = max(1, int(round(0.5 / np.median(np.diff(r.t)))))
    idx = np.unique(np.concatenate([np.arange(0, len(r.t), step), [len(r.t) - 1]]))
    f3 = {"leader_min_speed_mps": round(float(r.vA.min()), 4), "follower_min_speed_mps": round(float(r.vB.min()), 4),
          "leader_peak_speed_mps": round(float(r.vA.max()), 4), "t": _r(r.t[idx], 2), "vA": _r(r.vA[idx], 3),
          "vB": _r(r.vB[idx], 3), "errata": "E1",
          "note": "Level 1 historical replay of the PID standard profile as written (overlapping masks)"}
    body = {"realistic_stop_pid_vs_lqr": f1, "brake_threshold": f2, "reversing_leader_replay": f3}
    (out / "findings.json").write_text(json.dumps(body, indent=1), encoding="utf8")
    return body


def _obs_L(ctx):
    from .observer import observer_gain, plant_matrices
    Ao, _, Co = plant_matrices(ctx.lin.F_L, ctx.lin.G_L, ctx.veh.m)
    return observer_gain(Ao, Co, ctx.obs_poles)


def build_model(ctx: ex.Context, out: pathlib.Path) -> dict:
    """Constants and verified reference values for the interactive laboratories (site/assets/js/numeric.js recomputes everything else in
    the browser; tests/js/check_numeric.mjs compares the two). Nothing here is hand-typed: values come from the configs and the design code."""
    from .config import load_config
    lin, veh, d = ctx.lin, ctx.veh, ctx.design
    cc = load_config("controllers.yaml")
    g = ctx.gains
    body = {
        "plant": {"m": veh.m, "F_L": lin.F_L, "G_L": lin.G_L, "u_ref": lin.u_ref, "v_lin": veh.v_lin, "g": veh.g},
        "vehicle": {"alpha": veh.alpha, "Tm": veh.Tm, "omega_m": veh.omega_m, "beta": veh.beta, "Cr": veh.Cr, "rho": veh.rho, "Cd": veh.Cd,
                    "A_fr": veh.A_fr, "theta0": veh.theta0},
        "limits": {"u_min": ctx.u_lim[0], "u_max": ctx.u_lim[1], "u_max_source": ctx.u_lim_source[1]},
        "pid": {"zeta": cc["pid"]["zeta"]["value"], "wn": cc["pid"]["wn"]["value"], "tau0": cc["pid"]["tau0"]["value"],
                "kP": g.kP, "kI": g.kI, "kD": g.kD, "Tt": ctx.m("pid_Tt")},
        "lqr": {"Q_ratio": [float(x) for x in np.diag(d.Q) / cc["lqr"]["alpha_scale"]["value"]], "alpha_scale": cc["lqr"]["alpha_scale"]["value"],
                "R": float(d.R[0, 0]), "K": d.K.ravel().tolist(), "P": d.P.tolist(), "poles": [[float(z.real), float(z.imag)] for z in d.poles],
                "tau_bound": d.tau_bound, "k_aw": ctx.m("lqr_k_aw")},
        "observer": {"poles": [float(x) for x in ctx.obs_poles], "L": _obs_L(ctx).ravel().tolist()},
    }
    (out / "model.json").write_text(json.dumps(body, indent=1), encoding="utf8")
    return body


def build_lesson_data(ctx: ex.Context, out: pathlib.Path) -> None:
    """Precomputed (verified simulator) data for lesson demonstrations: anti-windup on/off and the LQR weight sweep."""
    from .config import load_config
    from .controllers import LQRObserverController, PIDController, lqr_design
    from .observer import Observer
    from .simulate import simulate
    cc = load_config("controllers.yaml")["lqr"]
    lo, hi = ctx.u_lim
    obs = lambda: Observer(ctx.lin.F_L, ctx.lin.G_L, ctx.veh.m, ctx.obs_poles)  # noqa: E731
    scn, _ = ex.matrix_scenarios(ctx)["src_standard"]
    plant = ex.make_plant("nonlinear", ctx)
    aw = {"scenario": "src_standard", "plant": "nonlinear", "gap_m": ctx.gaps["gap15"], "dt_out": DT_OUT, "u_max": hi, "u_min": lo, "runs": {}}
    for label, Tt in (("with_aw", ctx.m("pid_Tt")), ("without_aw", None)):
        c = PIDController(ctx.gains, lo, hi, Tt, rate_source="observer", observer=obs())
        r = simulate(plant, c, scn, ctx.gaps["gap15"], ctx.m("dt"))
        st = _step(ctx, r)
        ix = _export_index(r, st)
        _, met = r, ex.metrics(r, scn)
        aw["runs"][label] = {"t": _r(r.t[ix], 3), "e": _r(r.e[ix]), "u_req": _r(r.u_unsat[ix]), "u": _r(r.u[ix]), "eta": _r(r.extras["eta"][ix]),
                             "iae": round(met["iae_m_s"], 3), "peak_abs_e": round(float(np.abs(r.e).max()), 3),
                             "time_at_limit_s": round(met["time_at_saturation_s"], 3)}
    scn2, _ = ex.matrix_scenarios(ctx)["realistic_stop"]
    sweep = {"scenario": "realistic_stop", "plant": "nonlinear", "gap_m": ctx.gaps["gap15"], "R": cc["R"]["value"], "Q_ratio": cc["Q_ratio"]["value"], "rows": []}
    for a in (4, 8, 16, 32, 64, 128, 256, 512):
        dsg = lqr_design(ctx.lin.F_L, ctx.lin.G_L, ctx.veh.m, cc["Q_ratio"]["value"], a, cc["R"]["value"])
        c = LQRObserverController(dsg, obs(), lo, hi, ctx.m("lqr_k_aw"))
        r = simulate(plant, c, scn2, ctx.gaps["gap15"], ctx.m("dt"))
        met = ex.metrics(r, scn2)
        sweep["rows"].append({"alpha_scale": a, "K": dsg.K.ravel().tolist(), "poles": [[float(z.real), float(z.imag)] for z in dsg.poles],
                              "iae": round(met["iae_m_s"], 3), "peak_abs_u": round(float(np.abs(r.u).max()), 4), "rms_u": round(float(np.sqrt(np.mean(r.u ** 2))), 4), "peak_abs_e": round(float(np.abs(r.e).max()), 3),
                              "min_bumper_gap_m": round(met["min_bumper_gap_m"], 3), "collision": bool(r.collision_time is not None)})
    (out / "lesson_data.json").write_text(json.dumps({"anti_windup": aw, "lqr_sweep": sweep}, indent=1), encoding="utf8")


ROBUST_BRAKE_SCALES = (0.35, 0.50, 0.55, 0.56, 0.57, 0.58, 0.59, 0.60, 0.70, 0.85, 1.00)


def build_robust_explorer(ctx: ex.Context, out: pathlib.Path, results: pathlib.Path) -> None:
    """Data for the robustness and failure explorer: the verified runs per braking authority (reusing run_case),
    the sensor-noise and delay summaries already computed for the robustness page, and the local boundary scan / bisection results."""
    runs = {}
    for sc in ROBUST_BRAKE_SCALES:
        row = {}
        for c in ("pid_obs", "lqr_obs"):
            r, m = run_case(ctx, "nonlinear", "realistic_stop", "gap15", c, brake_scale=sc, T_end=ctx.rb("horizon"))
            ser = _series(r, 20)
            row[c] = {"t": ser["t"], "bumper_gap": ser["bumper_gap"], "vB": ser["vB"], "vA": ser["vA"], "u": ser["u"], "end": ser["end"],
                      "min_bumper_gap_m": _clean(m).get("min_bumper_gap_m"), "collision": bool(m.get("collision"))}
        runs[f"{sc:.2f}"] = row
    rob = json.loads((out / "robustness.json").read_text(encoding="utf8"))
    sub = [x for x in rob if x["scenario"] == "realistic_stop" and x["gap"] == "gap15" and x["category"] in ("nominal", "noise", "sensor_delay", "actuator_delay", "braking")]
    ver = json.loads((results / "p3c_verification.json").read_text(encoding="utf8"))
    doc = {"scenario": "realistic stop, 15 m spacing, nonlinear plant", "brake_scales": [f"{x:.2f}" for x in ROBUST_BRAKE_SCALES], "runs": runs,
           "summary_rows": sub, "boundary": {"scan": ver["local_scan"], "bisection": ver["bisection"]},
           "limits": ["local to this scenario and these two tunings", "vehicle length 4.5 m, brake gain scale and sensor models are assumptions",
                      "no formal guarantee: bisection resolution is the stated tolerance", "the sampled-data and noise results come from seeded runs"]}
    (out / "robust_explorer.json").write_text(json.dumps(doc), encoding="utf8")


def build_constants(ctx: ex.Context, out: pathlib.Path) -> dict:
    """Every number that the prose of the site mentions as a fact (scenario sizes, assumed lengths, tolerances...), read from the configs.
    Pages and scripts read THIS file; none of them types these numbers."""
    from .config import load_config
    V, S, T, C = (load_config(n) for n in ("vehicle.yaml", "scenarios.yaml", "study.yaml", "controllers.yaml"))
    v = lambda d, *path: __import__("functools").reduce(lambda a, k: a[k], path, d)["value"]   # noqa: E731
    k = {"vehicle_length_m": v(S, "corrected_study", "vehicle_length"), "gap_short_m": v(S, "corrected_study", "gap_second"),
         "gap_long_m": v(S, "corrected_study", "gap_headline"), "standstill_gap_min_m": v(S, "corrected_study", "standstill_gap_min"),
         "v_lin_mps": v(V, "parameters", "v_lin"), "v_cruise_mps": v(S, "realistic", "v_cruise"), "v0_mps": v(S, "realistic", "v0"),
         "a_brake_mps2": abs(v(S, "realistic", "a_brake")), "t_brake_s": v(S, "realistic", "t_brake"), "horizon_s": v(S, "realistic", "horizon"),
         "source_standard_end_s": v(S, "pid_standard", "t_end"), "a_up_source_mps2": v(S, "pid_standard", "a_acc"),
         "brake_torque_nm": abs(v(V, "actuator", "brake_torque_max")), "wheel_radius_m": v(V, "actuator", "wheel_radius_assumed"),
         "noise_seeds": v(T, "robustness", "noise_seeds"), "settling_band_m": v(T, "matched", "settling_band_m"),
         "tau_tolerance_pct": v(T, "matched", "tau_tolerance_rel") * 100, "tau_target_s": v(C, "lqr", "tau_target"),
         "run_dt_s": DT_OUT, "gear": int(v(V, "parameters", "gear_index")),
         "u_src_lo": v(T, "matched", "u_limits")[0], "u_src_hi": v(T, "matched", "u_limits")[1],
         "u_min_corrected": ctx.u_lim[0], "u_max_corrected": ctx.u_lim[1],
         "g_mps2": ctx.veh.g, "a_low_mps2": ctx.veh.g / 2.0, "a_high_mps2": ctx.veh.g / 3.0,
         "observer_pole_fast": abs(min(v(T, "matched", "observer_poles"))), "observer_pole_slow": abs(max(v(T, "matched", "observer_poles"))),
         }
    (out / "constants.json").write_text(json.dumps(k, indent=1), encoding="utf8")
    return k


def export_all(root: pathlib.Path, allow_dirty: bool = False) -> None:
    commit, dirty = _git_commit(root)
    if dirty and not allow_dirty:
        raise SystemExit("working tree has uncommitted changes outside site/data and results/: commit first (or --allow-dirty for a throwaway run)")
    ctx = ex.Context.load()
    out = root / "site" / "data"
    out.mkdir(parents=True, exist_ok=True)
    res = root / "results"
    build_lab(ctx, out)
    build_whatif(ctx, out)
    build_findings(ctx, out, res)
    (out / "top_speed.json").write_text((res / "top_speed.json").read_text(encoding="utf8"), encoding="utf8")
    build_pages_data(ctx, root, out)
    build_model(ctx, out)
    build_lesson_data(ctx, out)
    build_robust_explorer(ctx, out, res)
    build_constants(ctx, out)
    (out / "manifest.json").write_text(json.dumps({"git_commit": commit, "git_dirty": dirty,
                                                  "source": "scripts/p3_export_site_data.py"}, indent=1), encoding="utf8")


# ------------------------------------------------------------------------------------------------ remaining pages
def _tidy_source(src: str) -> str:
    import re
    src = re.sub(r";?\s*HW8 report p\.[0-9]+(?:-[0-9]+)?", "", src)
    return re.sub(r"HW8 report p\.[0-9]+", "HW8 report (author's copy)", src).strip("; ")


def _flatten(d, prefix=""):
    rows = []
    if isinstance(d, dict):
        if "source" in d and ("value" in d):
            rows.append({"name": prefix.rstrip("."), "value": d["value"], "unit": d.get("unit", ""), "source": _tidy_source(str(d["source"])),
                         "note": d.get("note", "")})
        else:
            for k, v in d.items():
                if k in ("schema",):
                    continue
                rows += _flatten(v, f"{prefix}{k}.")
    return rows


def build_frequency(ctx: ex.Context, out: pathlib.Path) -> dict:
    import control as ct
    from . import analysis as an
    lin, m = ctx.lin, ctx.veh.m
    P = an.plant_tf(lin.F_L, lin.G_L, m)
    ctrls = {"pid_ideal_rate": an.pid_tf(ctx.gains),
             "pid_obs": an.pid_observer_controller(ctx.gains, lin.F_L, lin.G_L, m, ctx.obs_poles),
             "lqr_obs": an.lqr_observer_controller(ctx.design, lin.F_L, lin.G_L, m, ctx.obs_poles)}
    _, margins = ex.gang_of_four(ctx)
    w = np.logspace(-2, 2, 240)
    res = {"omega": _r(w, 5), "controllers": {}, "margins": margins}
    for name, C in ctrls.items():
        g = an.gang_of_four(P, C)
        rr = {k: np.asarray(g[k](1j * w)).squeeze() for k in ("S", "T", "PS", "CS", "L")}
        poles = an.closed_loop_poles(P, C)
        ph = np.degrees(np.unwrap(np.angle(rr["L"])))
        ph_gc = float(np.interp(margins[name]["w_gc"], w, ph))
        ph = ph - 360.0 * np.ceil(ph_gc / 360.0)      # report the phase branch that is <= 0 at gain crossover (phase margin = 180 + phase there)
        res["controllers"][name] = {
            "abs_S": _r(abs(rr["S"]), 6), "abs_T": _r(abs(rr["T"]), 6), "abs_PS": _r(abs(rr["PS"]), 6), "abs_CS": _r(abs(rr["CS"]), 6),
            "L_db": _r(20 * np.log10(abs(rr["L"])), 3), "L_phase_deg": _r(ph, 3),
            "poles": [{"re": round(float(p.real), 5), "im": round(float(p.imag), 5)} for p in poles]}
    # as-coded (wrong sign) loops from the source scripts: reproduced only to explain the errata
    Lp = an.pid_loop_as_coded(ctx.gains, lin.F_L, lin.G_L, m)
    pp = ct.poles(ct.feedback(1, Lp))
    Lq = an.q2_loop_as_coded(ctx.design, lin.F_L, lin.G_L, m, ctx.obs_poles)
    pq = ct.poles(ct.feedback(1, Lq)) if hasattr(Lq, "A") else ct.poles(ct.feedback(1, Lq))
    res["as_coded_poles"] = {"pid": [{"re": round(float(p.real), 4), "im": round(float(p.imag), 4)} for p in pp],
                             "q2": [{"re": round(float(p.real), 4), "im": round(float(p.imag), 4)} for p in pq]}
    res["lqr_design"] = {"poles": [{"re": round(float(p.real), 5), "im": round(float(p.imag), 5)} for p in np.linalg.eigvals(ctx.design.A - ctx.design.B @ ctx.design.K)]
                         if hasattr(ctx.design, "K") else None}
    (out / "frequency.json").write_text(json.dumps(res, separators=(",", ":")), encoding="utf8")
    return res


def build_replay(ctx: ex.Context, out: pathlib.Path, root: pathlib.Path) -> dict:
    from .controllers import pid_gains_from_config
    gains = pid_gains_from_config(ctx.lin, ctx.veh.m)
    body = {}
    t = np.arange(0.0, 100.0 + 1e-9, 0.25)
    for key, scn in (("as_written", S.pid_standard(True)), ("intended", S.pid_standard(False))):
        r = replay_pid(scn, gains, ctx.lin, ctx.veh.m, 1.2, 0.1)
        body[key] = {"vA": _r(np.interp(t, r.t, r.vA), 3), "vB": _r(np.interp(t, r.t, r.vB), 3), "e": _r(np.interp(t, r.t, r.e), 4),
                     "leader_min": round(float(r.vA.min()), 4), "follower_min": round(float(r.vB.min()), 4)}
    body["t"] = _r(t, 2)
    gates = root / "docs" / "generated" / "p1_gates.json"
    body["gates"] = json.loads(gates.read_text(encoding="utf8")) if gates.exists() else []
    (out / "replay.json").write_text(json.dumps(body, separators=(",", ":")), encoding="utf8")
    return body


def build_errata(root: pathlib.Path, out: pathlib.Path) -> list:
    rows = []
    for line in (root / "docs" / "ERRATA.md").read_text(encoding="utf8").splitlines():
        if line.startswith("| E") and len(re.split(r"(?<!\\)\|", line)) >= 7:
            # markdown table row: split on unescaped pipes only, then unescape "\\|" inside cells (e.g. |e|, |u|)
            c = [x.replace("\\|", "|").strip() for x in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
            rows.append({"id": c[0], "where": _tidy_source(c[1].replace("`", "")), "finding": _tidy_source(c[2].replace("`", "").replace("**", "")),
                         "effect": _tidy_source(c[3].replace("`", "").replace("**", "")), "status": c[4].replace("**", "")})
    rp = root / "results" / "p3c_verification.json"
    for r in rows:      # the measured value is generated, never typed into the markdown
        if r["id"] == "E15" and rp.exists():
            c = json.loads(rp.read_text(encoding="utf8"))["requirements"]["controllers"]["lqr_obs"]["a_minus_g_over_2"]
            r["effect"] += f" Measured here: opposite-sign excursion {100 * c['opposite_excursion_fraction']:.2f} % of the peak, {c['sign_reversals']} sign reversals, same-sign rebound {100 * c['same_sign_rebound_fraction']:.2f} % of the peak."
    (out / "errata.json").write_text(json.dumps(rows, indent=1), encoding="utf8")
    return rows


def build_params(ctx: ex.Context, out: pathlib.Path) -> list:
    from .config import load_config
    rows = []
    for fname in ("vehicle.yaml", "controllers.yaml", "scenarios.yaml", "study.yaml"):
        for r in _flatten(load_config(fname)):
            if r["value"] is None:
                continue
            rows.append({"file": fname, **r})
    (out / "params.json").write_text(json.dumps(rows, indent=1, default=str), encoding="utf8")
    return rows


def build_tests(root: pathlib.Path, out: pathlib.Path) -> dict:
    import sys
    cp = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-W", "ignore::DeprecationWarning"], cwd=root, capture_output=True, text=True)
    per = {}
    for line in cp.stdout.splitlines():
        if "::" in line:
            f = line.split("::")[0].replace("tests/", "").replace("tests\\", "")
            per[f] = per.get(f, 0) + 1
    neg = sum(1 for line in cp.stdout.splitlines() if any(k in line for k in ("negative", "mutat", "_fail", "raises", "wrong", "not_", "bogus", "survive", "differ")))
    body = {"total": sum(per.values()), "per_file": per, "names_suggesting_a_negative_case": neg,
            "note": "counted from pytest --collect-only; the negative-case count is a name heuristic, not a proof"}
    (out / "tests.json").write_text(json.dumps(body, indent=1), encoding="utf8")
    return body


def build_robustness(root: pathlib.Path, out: pathlib.Path) -> list:
    import csv
    rows = []
    for r in csv.DictReader(open(root / "results" / "robustness_aggregate.csv", encoding="utf8")):
        for k in ("value", "worst_min_bumper_gap_m", "worst_max_abs_e_m", "mean_iae_m_s", "worst_peak_decel_mps2", "mean_time_at_saturation_s", "mean_time_at_saturation_moving_s"):
            r[k] = round(float(r[k]), 5)
        for k in ("n_runs", "collisions", "close_gap_runs"):
            r[k] = int(r[k])
        rows.append(r)
    (out / "robustness.json").write_text(json.dumps(rows, separators=(",", ":")), encoding="utf8")
    return rows


OBS_WINDOWS = (("cruise, leader at constant speed", 30.0, 44.0), ("leader braking", 45.0, 55.0), ("after the leader has stopped", 60.0, 70.0))


def observer_estimate(ctx: ex.Context, res: SimResult) -> np.ndarray:
    """Rate estimate of the shared observer, replayed on a finished run (it is fed the previous applied input, as in the controllers)."""
    from .observer import Observer
    obs = Observer(ctx.lin.F_L, ctx.lin.G_L, ctx.veh.m, ctx.obs_poles)
    return np.array([obs.step(res.dt, res.e[k], res.u[k - 1] if k else 0.0)[1] for k in range(len(res.t))])


def build_observer(ctx: ex.Context, out: pathlib.Path) -> dict:
    """Observer rate estimate against the true spacing rate on the realistic stop (nonlinear plant, 15 m), per controller."""
    body = {"scenario": "realistic_stop", "gap": "gap15", "plant": "nonlinear", "windows": [], "series": {}}
    step = None
    for c in ("pid_obs", "lqr_obs"):
        res, _ = run_case(ctx, "nonlinear", "realistic_stop", "gap15", c, T_end=ctx.rb("horizon"))
        step = step or max(1, int(round(DT_OUT / res.dt)))
        est = observer_estimate(ctx, res)
        err = res.edot - est   # estimation error = TRUE minus ESTIMATE (same convention as docs/ANALYSIS_NOTES.md and lesson 6/7)
        body["series"][c] = {"estimate": _r(est[::step], 4), "true_rate": _r(res.edot[::step], 4), "u": _r(res.u[::step], 4), "vB": _r(res.vB[::step], 4)}
        body.setdefault("t", _r(res.t[::step], 3))
        for name, a, b in OBS_WINDOWS:
            w = (res.t >= a) & (res.t < b)
            body["windows"].append({"controller": c, "name": name, "t0": a, "t1": b, "max_abs_error_mps": round(float(np.abs(err[w]).max()), 3), "max_abs_true_rate_mps": round(float(np.abs(res.edot[w]).max()), 3)})
    (out / "observer.json").write_text(json.dumps(body, separators=(",", ":")), encoding="utf8")
    return body


def build_pages_data(ctx: ex.Context, root: pathlib.Path, out: pathlib.Path) -> None:
    build_frequency(ctx, out)
    build_replay(ctx, out, root)
    build_errata(root, out)
    build_params(ctx, out)
    build_tests(root, out)
    build_robustness(root, out)
    build_observer(ctx, out)
    (out / "margins.json").write_text((root / "results" / "margins.json").read_text(encoding="utf8"), encoding="utf8")
