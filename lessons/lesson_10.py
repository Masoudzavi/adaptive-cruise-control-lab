"""Lesson 9: robustness to weaker braking."""
from acc_lab import experiments as ex
from acc_lab.site_data import run_case

ctx = ex.Context.load()
for scale in (1.0, 0.7, 0.5, 0.35):
    for c in ("pid_obs", "lqr_obs"):
        m = run_case(ctx, "nonlinear", "realistic_stop", "gap15", c, brake_scale=scale, T_end=70.0)[1]
        print(f"brake scale {scale:4.2f}  {c:8s} min bumper gap {m['min_bumper_gap_m']:6.2f} m  collision: {m['collision']}")
