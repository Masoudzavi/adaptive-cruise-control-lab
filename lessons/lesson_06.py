"""Lesson 6: Lyapunov energy of the LQR loop: V = x'Px, its decay rate, and how conservative the bound is."""
import numpy as np
from acc_lab import experiments as ex

d = ex.Context.load().design
lamP = np.linalg.eigvalsh(d.P)
Qbar = d.Q + d.K.T @ d.R @ d.K                      # Q + K'RK, the energy drain
lamQ = np.linalg.eigvalsh(Qbar)
print("eigenvalues of P     :", np.array2string(lamP, precision=3))
print("eigenvalues of Q-bar :", np.array2string(lamQ, precision=3))
Acl = d.A - d.B @ d.K
rng = np.random.default_rng(0)
worst = max(abs(2 * x @ d.P @ Acl @ x + x @ Qbar @ x) for x in rng.normal(size=(100, 3)))
print(f"largest |dV/dt + x' Qbar x| over 100 random states: {worst:.1e}  (the identity V-dot = -x' Qbar x)")
rate = lamQ.min() / lamP.max()
print(f"guaranteed decay: V <= V(0) exp(-t/{1 / rate:.2f} s)  ->  amplitude time constant 2*lamP_max/lamQ_min = {d.tau_bound:.1f} s")
slow = max(d.poles.real)
print(f"actual slowest closed-loop pole {slow:.4f} 1/s -> amplitude time constant {-1 / slow:.2f} s: the bound is {d.tau_bound / (-1 / slow):.0f} times too pessimistic")

# 1. the height of the bowl at the start is the optimal cost-to-go
x0 = np.array([4.0, 2.0, 6.0])
dt, n = 0.001, 80000
x, cost = x0.copy(), 0.0
for _ in range(n):
    u = -(d.K @ x).item()
    cost += dt * (x @ d.Q @ x + d.R[0, 0] * u * u)
    x = x + dt * (Acl @ x)
print(f"x0' P x0 = {x0 @ d.P @ x0:.2f}   cost integrated along the closed-loop path = {cost:.2f}")
# 2. the largest level set in which the input limits are never reached (saturation cannot occur inside it)
ctx = ex.Context.load()
u_lo, u_hi = ctx.u_lim
c_star = min(u_hi ** 2, u_lo ** 2) / (d.K @ np.linalg.inv(d.P) @ d.K.T).item()
print(f"the level set V <= {c_star:.1f} keeps |K x| within the limits [{u_lo}, {u_hi:.4f}]; the start above has V = {x0 @ d.P @ x0:.1f}")
