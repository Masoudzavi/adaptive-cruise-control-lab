"""P3C: independent verification and before/after report. Writes results/p3c_verification.json and docs/generated/p3c_report.md.

'before' = the source's increment limits [-1.2, 1.0] (upper limit above the throttle ceiling 1 - u_ref);
'after'  = actuator-consistent limits [-1.2, 1 - u_ref] used by the corrected levels. The historical replay is not touched."""
from __future__ import annotations

import json
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from acc_lab import experiments as ex  # noqa: E402
from acc_lab import verification as v  # noqa: E402
from acc_lab.site_data import run_case  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
KEYS = ("iae_m_s", "rms_e_m", "peak_pos_e_m", "peak_neg_e_m", "min_bumper_gap_m", "standstill_error_m", "min_ttc_s", "min_headway_s",
        "settling_time_brake_phase_s", "overshoot_brake_phase_m", "termination_reason", "duration_s")


@contextmanager
def limits(kind: str):
    orig = ex.Context.u_lim
    if kind == "before":
        ex.Context.u_lim = property(lambda self: self.u_lim_source)
    try:
        yield
    finally:
        ex.Context.u_lim = orig


def before_after(ctx):
    rows = []
    for sc in ("realistic_rolling", "realistic_stop", "src_standard", "q2_rolling", "q2_stop"):
        for c in ex.MATCHED:
            row = {"scenario": sc, "controller": c}
            for kind in ("before", "after"):
                with limits(kind):
                    res, m = run_case(ctx, "nonlinear", sc, "gap15", c)
                row[kind] = {k: (None if isinstance(m.get(k), float) and np.isnan(m[k]) else m.get(k)) for k in KEYS}
                row[kind]["time_requested_above_actuator_ceiling_s"] = float(np.sum(res.u_unsat > ctx.u_lim[1] + 1e-12) * ctx.m("dt"))
                row[kind]["max_applied_increment"] = float(res.u.max())
            rows.append(row)
    return rows


def main():
    ctx = ex.Context.load()
    F, G, ur = ctx.lin.F_L, ctx.lin.G_L, ctx.lin.u_ref
    lo = ctx.u_lim[0]
    chain = {"u_ref": ur, "u_limits_source": list(ctx.u_lim_source), "u_limits_corrected": list(ctx.u_lim),
             "throttle_ceiling_increment": 1.0 - ur, "min_total_command": ur + lo,
             "brake_actuator_force_at_min_command_N": G * (ur + lo),
             "resistance_at_v_lin_N": G * ur, "net_force_at_v_lin_and_min_command_N": G * (ur + lo) - G * ur}
    out = {"actuator_chain": chain, "structure": v.structure_checks(ctx), "frequency": v.frequency_checks(ctx),
           "observer_error": v.observer_error_analysis(ctx), "bisection": v.bisection_convergence(ctx), "local_scan": v.local_scan(ctx),
           "before_after": before_after(ctx)}
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "p3c_verification.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("wrote results/p3c_verification.json")


if __name__ == "__main__":
    main()
