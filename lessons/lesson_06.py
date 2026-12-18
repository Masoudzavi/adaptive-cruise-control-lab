"""Lesson 6: an observer that estimates the spacing rate from the gap alone (realistic stop, 15 m, nonlinear plant, LQR + observer)."""
import numpy as np
from acc_lab import experiments as ex
from acc_lab.site_data import OBS_WINDOWS, observer_estimate, run_case

ctx = ex.Context.load()
res, _ = run_case(ctx, "nonlinear", "realistic_stop", "gap15", "lqr_obs", T_end=ctx.rb("horizon"))
est = observer_estimate(ctx, res)           # same order as the controller: previous applied input
err = res.edot - est   # estimation error = true minus estimate
print("observer poles:", ctx.obs_poles)
for name, a, b in OBS_WINDOWS:
    w = (res.t >= a) & (res.t < b)
    print(f"{name:34s} t = {a:2.0f}-{b:2.0f} s: true rate within {np.abs(res.edot[w]).max():.2f} m/s, max |true rate - estimate| = {np.abs(err[w]).max():.3f} m/s")
k = int(round(69.9 / res.dt))
print(f"at t = 69.9 s: follower speed {res.vB[k]:.3f} m/s, input {res.u[k]:.2f} (limit {ctx.u_lim[0]}), true rate {res.edot[k]:.3f} m/s, estimate {est[k]:.3f} m/s")
