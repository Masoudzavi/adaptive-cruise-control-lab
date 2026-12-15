"""Lesson 2: from force to the linear model at 20 m/s."""
from acc_lab import experiments as ex

ctx = ex.Context.load()
v, lin = ctx.veh, ctx.lin
print(f"mass {v.m:.0f} kg, linearisation speed {v.v_lin:.0f} m/s")
print(f"u_ref = {lin.u_ref:.7f}   (command that holds 20 m/s)")
print(f"F_L   = {lin.F_L:.4f} N s/m   (slope of the net force with speed)")
print(f"G_L   = {lin.G_L:.3f} N      (net force per unit command)")
print(f"net force at 20 m/s, u_ref: {v.force(20.0, lin.u_ref):+.6f} N (should be ~0)")
print(f"net force at 40 m/s, u = 1: {v.force(40.0, 1.0):+.1f} N;  at 42 m/s: {v.force(42.0, 1.0):+.1f} N;  top speed {v.top_speed(1.0):.2f} m/s")
