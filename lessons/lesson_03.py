"""Lesson 3: PID by pole placement."""
import numpy as np
from acc_lab import analysis as an, experiments as ex

ctx = ex.Context.load()
g, lin, m = ctx.gains, ctx.lin, ctx.veh.m
print(f"kP = {g.kP:.8f}  kI = {g.kI:.8f}  kD = {g.kD:.8f}")
poles = np.sort(an.closed_loop_poles(an.plant_tf(lin.F_L, lin.G_L, m), an.pid_tf(g)).real)
print("closed-loop poles of the ideal-derivative loop:", np.round(poles, 5))
print(f"slowest pole {poles.max():.5f} 1/s -> dominant time constant {-1 / poles.max():.2f} s")

# Doubling wn with zeta and tau0 fixed: inspect the WHOLE expression, not a rule of thumb
from acc_lab.config import load_config, require
from acc_lab.controllers import pid_gains
c = load_config("controllers.yaml")["pid"]
zeta, wn, tau0 = require(c["zeta"]), require(c["wn"]), require(c["tau0"])
g_a, g_b = pid_gains(lin, m, zeta, wn, tau0), pid_gains(lin, m, zeta, 2 * wn, tau0)
print(f"wn {wn} -> {2 * wn} rad/s: kP x {g_b.kP / g_a.kP:.6f}, kI x {g_b.kI / g_a.kI:.3f}, kD x {g_b.kD / g_a.kD:.3f}")
print(f"kP = (m/G_L)(wn^2 + 2 zeta wn tau0): wn^2 term x4, 2 zeta wn tau0 term x2, so the sum grows by less than 4")
