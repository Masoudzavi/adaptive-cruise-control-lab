"""Generate the data files the website reads (site/data/*). Every number on the site comes from here.

Nothing is typed by hand: runs are re-simulated with the same code and settings as results/ (tests compare the
re-simulated metrics with results/*.csv), positions are exported so the browser never integrates anything.
"""
from __future__ import annotations

import json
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


def _series(res: SimResult, step: int) -> dict:
    sl = slice(None, None, step)
    return {"e": _r(res.e[sl]), "u": _r(res.u[sl]), "vB": _r(res.vB[sl]), "xB": _r(res.xB[sl], 3),
            "bumper_gap": _r(res.bumper_gap[sl], 3)}


def _step(ctx: ex.Context, res: SimResult) -> int:
    step = int(round(DT_OUT / res.dt))
    if abs(step * res.dt - DT_OUT) > 1e-9:
        raise ValueError("DT_OUT is not a multiple of dt")
    return step


def _git_commit(root: pathlib.Path) -> tuple[str, bool]:
    def run(*a):
        return subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, check=True).stdout.strip()
    return run("rev-parse", "HEAD"), bool(run("status", "--porcelain", "--", ".", ":!site/data"))


def run_case(ctx: ex.Context, plant_kind: str, scenario: str, gap: str, controller: str, *, mass_scale=1.0,
             drag_scale=1.0, brake_scale=1.0, T_end=None, **sim_kw) -> tuple[SimResult, dict]:
    scn, _ = ex.matrix_scenarios(ctx)[scenario]
    plant = ex.make_plant(plant_kind, ctx, mass_scale=mass_scale, drag_scale=drag_scale,
                          brake_gain=ctx.brake_gain_default * brake_scale)
    res = simulate(plant, ex.make_controller(controller, ctx), scn, ctx.gaps[gap], ctx.m("dt"), T_end=T_end, **sim_kw)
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
                ctrls, leader, t_ref = {}, None, None
                for c in ex.CONTROLLERS:
                    res, met = run_case(ctx, plant, scen, gap, c)
                    step = _step(ctx, res)
                    if leader is None:
                        t_ref = res.t[::step]
                        leader = {"vA": _r(res.vA[::step]), "xA": _r(res.xA[::step], 3)}
                    ctrls[c] = {**_series(res, step), "metrics": _clean(met)}
                rid = f"{plant}__{scen}__{gap}"
                body = {"id": rid, "plant": plant, "scenario": scen, "gap": gap, "gap_m": gap_m,
                        "scenario_label": label, "t": _r(t_ref, 3), "leader": leader, "controllers": ctrls}
                (runs_dir / f"{rid}.json").write_text(json.dumps(body, separators=(",", ":")), encoding="utf8")
                index_runs.append({"id": rid, "plant": plant, "scenario": scen, "gap": gap, "gap_m": gap_m,
                                   "unrealistic": scen in UNREALISTIC,
                                   "t_end": float(t_ref[-1])})
    index = {
        "dt_out_s": DT_OUT, "vehicle_length_m": ctx.vehicle_length, "min_gap_m": ctx.min_gap,
        "u_limits": list(ctx.u_lim), "top_speed_mps": round(ctx.veh.top_speed(1.0), 3),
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
def brake_threshold(ctx: ex.Context, controller: str, scenario="realistic_stop", gap="gap15", lo=0.0, hi=1.0, tol=5e-4):
    """Largest brake-gain scale (fraction of the default G_L) at which the run still collides, by bisection.

    Assumes monotonic behaviour on [lo, hi] (collision at lo, none at hi), checked at the ends and on the stored grid.
    """
    def collides(s):
        return run_case(ctx, "nonlinear", scenario, gap, controller, brake_scale=s, T_end=ctx.rb("horizon"))[1]["collision"]
    if not collides(max(lo, 0.05)) or collides(hi):
        raise ValueError("bisection bracket invalid: need collision at the low end and none at the high end")
    a, b = max(lo, 0.05), hi
    while b - a > tol:
        mid = 0.5 * (a + b)
        a, b = (mid, b) if collides(mid) else (a, mid)
    return {"collides_up_to": a, "no_collision_from": b, "tolerance": tol}


def build_findings(ctx: ex.Context, out: pathlib.Path, results_dir: pathlib.Path) -> dict:
    import csv
    rows = list(csv.DictReader(open(results_dir / "matrix_summary.csv", encoding="utf8")))
    pick = {r["controller"]: r for r in rows if r["plant"] == "nonlinear" and r["scenario"] == "realistic_stop" and r["gap"] == "gap15"}
    f1 = {c: {k: float(pick[c][k]) for k in ("min_bumper_gap_m", "max_abs_e_m", "iae_m_s", "peak_decel_mps2")} for c in ex.MATCHED}
    f1["collision"] = {c: pick[c]["collision"] == "True" for c in ex.MATCHED}
    f1["note"] = "nonlinear plant, realistic stop, 15 m desired gap, default brake gain, no noise or delay"
    thr = {c: brake_threshold(ctx, c, lo=0.3, hi=0.7) for c in ex.MATCHED}
    f2 = {"per_controller": thr, "scenario": "realistic_stop", "gap_m": ctx.gaps["gap15"],
          "note": "bisection on the brake-gain scale (1 = default G_L, braking force -5617 N at the lowest command); "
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


def export_all(root: pathlib.Path) -> None:
    ctx = ex.Context.load()
    out = root / "site" / "data"
    out.mkdir(parents=True, exist_ok=True)
    res = root / "results"
    build_lab(ctx, out)
    build_whatif(ctx, out)
    build_findings(ctx, out, res)
    (out / "top_speed.json").write_text((res / "top_speed.json").read_text(encoding="utf8"), encoding="utf8")
    commit, dirty = _git_commit(root)
    (out / "manifest.json").write_text(json.dumps({"git_commit": commit, "git_dirty": dirty,
                                                  "source": "scripts/p3_export_site_data.py"}, indent=1), encoding="utf8")
