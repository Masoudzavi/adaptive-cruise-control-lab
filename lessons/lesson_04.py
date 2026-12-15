"""Lesson 4: saturation and anti-windup (corrected linear model, unrealistic source-style Q2 rolling profile, 100 m spacing)."""
import numpy as np
from acc_lab import experiments as ex
from acc_lab.controllers import PIDController
from acc_lab.observer import Observer
from acc_lab.simulate import simulate

ctx = ex.Context.load()
scn = ex.matrix_scenarios(ctx)["q2_rolling"][0]
lo, hi = ctx.u_lim
for Tt, label in ((ctx.m("pid_Tt"), "with anti-windup (Tt = 0.1 s)"), (None, "without anti-windup")):
    obs = Observer(ctx.lin.F_L, ctx.lin.G_L, ctx.veh.m, ctx.obs_poles)
    c = PIDController(ctx.gains, lo, hi, Tt, rate_source="observer", observer=obs)
    r = simulate(ex.make_plant("linear_full", ctx), c, scn, ctx.gaps["gap100"], ctx.m("dt"))
    sat = float(((r.u <= lo + 1e-9) | (r.u >= hi - 1e-9)).sum() * r.dt)
    print(f"{label:32s} time at an input limit {sat:4.1f} s   IAE {np.trapezoid(abs(r.e), r.t):6.1f} m s   max |e| {abs(r.e).max():.2f} m")
