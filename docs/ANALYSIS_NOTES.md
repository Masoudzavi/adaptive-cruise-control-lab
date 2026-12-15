# Analysis notes (P1)

## Sign convention and the loops
`P(s) = G_L/(m s^2 + F_L s)` maps the throttle increment `u` to minus the distance error. The controller acts as
`u = C(s) e`; the loop `L = P C` is closed with negative feedback. The source scripts closed a positive-feedback
loop (ERRATA E4, E5).

## The loops are conditionally stable
With the loop gain scaled by `k`, both closed loops are stable **only for `k` above a lower threshold `k_min < 1`**
and, in the linear model, **for every larger `k`: there is no upper gain limit**. python-control's `margin` reports
`k_min` as the "gain margin" (a factor below 1: the gain may be *reduced* by that factor, never increased
into instability). Reducing the gain (a weaker actuator, a saturating actuator, a lower-gain brake) is the
dangerous direction. This holds in the linear model only; actuator saturation, delay and unmodelled dynamics
limit the real upper margin, and the delay margin is measured separately (P2).

### PID (Routh)
Characteristic polynomial of `1 + k P C`:
`m s^3 + (F_L + k G_L kD) s^2 + k G_L kP s + k G_L kI`. All coefficients are positive for `k > 0`; the only Routh
condition is `(F_L + k G_L kD)(k G_L kP) > m k G_L kI`, i.e.
`k > k_min = (m kI/kP - F_L)/(G_L kD)`. Derived value 0.04465 (test: agrees with python-control to 1e-4 relative;
poles stable just above, unstable just below, stable up to k = 1e5).

### LQR + observer (Hurwitz minors)
The closed-loop polynomial is `chi_k(s) = D_P D_C + k N_P N_C` (degree 5). `k_min` is the largest positive real
root of the Hurwitz minors of `chi_k` (computed symbolically in `tests/test_gain_margin.py`, Berkowitz
determinants). Single positive root, 0.103983; python-control gives 0.1039833; no root above it, so there is no
upper limit. The test also checks the poles on both sides of `k_min` and at k = 10 and 1000.

## Leader-speed term (P1 condition 2)
For a leader at constant speed `v_A` the correct linear plant has the disturbance `d = (F_L/m)(v_A - v_lin)`.
With the PID, `E(s) = d / chi(s)` where `chi` is the closed-loop cubic, so `e(t) = d h(t)` with `h` the inverse
Laplace transform of `1/chi`. For `v_A = 30 m/s`: `d = 0.227087 m/s^2`, peak `e = 0.0896832 m` at `t = 2.974 s`.
The simulator gives 0.089743 m at dt = 0.01 s (relative error 6.7e-4, halving with dt, first order). The reduced
(source) model gives exactly 0, which is why the source scenarios could not show this effect.
