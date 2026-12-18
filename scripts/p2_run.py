"""Run the P2 experiments and write every generated number to results/ (CSV + JSON).

    .venv/Scripts/python scripts/p2_run.py        (about 10 minutes serial; --jobs N uses N processes where the OS allows)

Nothing is typed by hand: summary.md, figures and the website read these files only.
"""
import csv
import hashlib
import json
import pathlib
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import control
import numpy as np
import scipy

from acc_lab import experiments as ex

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "results"


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.9g}" if isinstance(v, float) else v) for k, v in r.items()})


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def main():
    OUT.mkdir(exist_ok=True)
    ctx = ex.Context.load()
    jobs = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 1
    if jobs > 1:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            mat = list(pool.map(ex.run_matrix_case, ex.matrix_jobs(ctx), chunksize=2))
            rob = list(pool.map(ex.run_robustness_case, ex.robustness_jobs(ctx), chunksize=4))
    else:
        mat = [ex.run_matrix_case(j) for j in ex.matrix_jobs(ctx)]
        rob = [ex.run_robustness_case(j) for j in ex.robustness_jobs(ctx)]
    write_csv(OUT / "matrix_summary.csv", [r for r, _ in mat])
    ts_rows = []
    for _, ts in mat:
        for i in range(len(ts["t"])):
            ts_rows.append({"run_id": ts["run_id"], **{k: float(ts[k][i]) for k in ("t", "e", "edot", "u", "vA", "vB", "bumper_gap")}})
    write_csv(OUT / "matrix_timeseries.csv", ts_rows)
    write_csv(OUT / "robustness_summary.csv", rob)

    # aggregate over noise seeds: worst case and collision count per (category, param, value, scenario, gap, controller)
    groups = defaultdict(list)
    for r in rob:
        groups[(r["category"], r["param"], r["value"], r["scenario"], r["gap"], r["controller"])].append(r)
    agg = []
    for (cat, par, val, scn, gap, ctl), rs in groups.items():
        agg.append({"category": cat, "param": par, "value": val, "scenario": scn, "gap": gap, "controller": ctl, "n_runs": len(rs),
                    "collisions": sum(r["collision"] for r in rs), "close_gap_runs": sum(r["close_gap_flag"] for r in rs),
                    "worst_min_bumper_gap_m": min(r["min_bumper_gap_m"] for r in rs),
                    "worst_max_abs_e_m": max(r["max_abs_e_m"] for r in rs),
                    "mean_iae_m_s": float(np.mean([r["iae_m_s"] for r in rs])),
                    "worst_peak_decel_mps2": max(r["peak_decel_mps2"] for r in rs),
                    "mean_time_at_saturation_s": float(np.mean([r["time_at_saturation_s"] for r in rs])),
                    "mean_time_at_saturation_moving_s": float(np.mean([r["time_at_saturation_moving_s"] for r in rs]))})
    write_csv(OUT / "robustness_aggregate.csv", agg)

    fr, margins = ex.gang_of_four(ctx)
    write_csv(OUT / "gof_frequency_response.csv", fr)
    (OUT / "top_speed.json").write_text(json.dumps(ex.top_speed_check(ctx, [r for r, _ in mat]), indent=2), encoding="utf8")
    (OUT / "margins.json").write_text(json.dumps(margins, indent=2), encoding="utf8")

    cfg_hash = {p.name: hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in sorted((ROOT / "configs").glob("*.yaml"))}
    manifest = {"git_commit": git("rev-parse", "HEAD"), "git_dirty": bool(git("status", "--porcelain", "--", ".", ":!results")),
                "python": sys.version.split()[0], "numpy": np.__version__, "scipy": scipy.__version__, "control": control.__version__,
                "config_sha256": cfg_hash, "matrix_runs": len(mat), "robustness_runs": len(rob), "dt_s": ctx.m("dt"),
                "level_labels": {"linear_full": "Level 2 corrected linear plant (valid near 20 m/s only)",
                                 "nonlinear": "Level 3 nonlinear extension"},
                "matched_controller_settings": {"u_limits": list(ctx.u_lim), "observer_poles": list(ctx.obs_poles),
                                                "vehicle_length_m": ctx.vehicle_length, "standstill_gap_m": ctx.min_gap}}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(f"matrix runs {len(mat)}, robustness runs {len(rob)}; wrote {OUT}")


if __name__ == "__main__":
    main()
