"""Lesson 3: PID by pole placement."""
import numpy as np
from acc_lab import analysis as an, experiments as ex

ctx = ex.Context.load()
g, lin, m = ctx.gains, ctx.lin, ctx.veh.m
print(f"kP = {g.kP:.8f}  kI = {g.kI:.8f}  kD = {g.kD:.8f}")
poles = np.sort(an.closed_loop_poles(an.plant_tf(lin.F_L, lin.G_L, m), an.pid_tf(g)).real)
print("closed-loop poles of the ideal-derivative loop:", np.round(poles, 5))
print(f"slowest pole {poles.max():.5f} 1/s -> dominant time constant {-1 / poles.max():.2f} s")
