"""Lesson 6: an observer that estimates the spacing rate from the gap alone (corrected linear model, realistic stop, 15 m)."""
import numpy as np
from acc_lab import experiments as ex
from acc_lab.observer import Observer
from acc_lab.simulate import simulate

ctx = ex.Context.load()
scn = ex.matrix_scenarios(ctx)["realistic_stop"][0]
r = simulate(ex.make_plant("linear_full", ctx), ex.make_controller("lqr_obs", ctx), scn, ctx.gaps["gap15"], ctx.m("dt"), T_end=70.0)
obs = Observer(ctx.lin.F_L, ctx.lin.G_L, ctx.veh.m, ctx.obs_poles)
est = np.array([obs.step(r.dt, r.e[k], r.u[k - 1] if k else 0.0)[1] for k in range(len(r.t))])   # same order as the controller: previous input
err = est - r.edot
print("observer poles:", ctx.obs_poles)
for name, a, b in (("cruise, leader at constant speed", 30, 44), ("leader braking at -3 m/s^2", 45, 55), ("after the leader stopped", 60, 70)):
    w = (r.t >= a) & (r.t < b)
    print(f"{name:34s} t = {a:2d}-{b:2d} s: max |estimate - true rate| = {np.abs(err[w]).max():.3f} m/s")
