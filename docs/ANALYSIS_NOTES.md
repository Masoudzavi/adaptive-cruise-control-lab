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

## Delay notes (P2)
Sensor delay and actuator delay give bit-identical trajectories in the P2 studies because the observer inside the
controller is fed the **commanded** input: a causal, time-invariant controller that starts at rest commutes with a
pure delay, so only the total loop delay matters. An observer fed the **applied** (delayed) input
(`simulate(..., observer_input="applied")`) does not have this property and the two delays then differ; a test pins
both facts. With gap noise the equivalence is also not exact (noise is drawn per step).

## Top speed of the nonlinear plant (P3 prerequisite)
At full throttle (u_total = 1) in 2nd gear the net force is +229.8 N at 40 m/s and -503.7 N at 42 m/s; the force
balance gives a top speed of 40.64 m/s (`VehicleParams.top_speed`). The torque curve is extrapolated (engine speed
alpha v = 1016 rad/s against the map peak at 420 rad/s) and there is no gear shifting: a property of the recovered
model. The source-style profiles (leader 32.7-101.75 m/s) exceed it, so the nonlinear follower saturates at 40.64 m/s
and falls 1.5-2.5 km behind (max |e| 1475-2501 m, `results/top_speed.json`), whereas the unbounded linear plant
tracks them. The realistic profiles (leader at most 30 m/s) stay below it.

## Observer bias at standstill (found while writing lesson 6)
The shared observer (poles -2, -6) is built on the linear model and assumes the leader does not accelerate. On the
realistic stop (nonlinear plant, 15 m) its estimate of the spacing rate is within 0.28 m/s while cruising, up to
about 2.4 m/s while the leader brakes, and 3.73 m/s **after both vehicles have stopped**, when the true rate is
exactly 0. It drifts while the input is held at its lower limit (-1.2) and nothing moves. Both matched controllers
use this estimate. Likely cause (a reading, not proven): the observer's model expects the follower to respond to the
commanded braking and a stopped car does not. The linear_full run shows the same 3.73 m/s, so it is not specific to
the nonlinear no-reverse constraint. Numbers: `lessons/lesson_06.py`, `site/data/observer.json`. Open for the author:
whether to add a standstill treatment in a later study (not done; it would change the matched design).

## Time at input limit (checked)
Yes: in the realistic stop all of the time at an input limit happens while the follower stands still (moving: 0.0 s,
standing: 2.85 s PID and 4.18 s LQR on the nonlinear plant). `time_at_saturation_s` is kept and split into
`time_at_saturation_moving_s` and `time_at_saturation_standing_s` (standstill speed 0.1 m/s, assumed, `configs/study.yaml`).


## Observer error: sign convention and derivation (P3C/P3D)

Estimation error is always **true minus estimate**, err = x - x_hat, x = [e, e_dot]. With the observer fed the commanded increment u:

err' = (Ao - L Co) err + [0, 1]^T delta(t),   delta = e_ddot + (F_L/m) e_dot + (G_L/m) u.

delta is everything the observer model leaves out: the unknown leader acceleration a_A, the leader-speed term of the full linearisation,
plant nonlinearity, and the mismatch between the commanded input and the force the plant really produces. At standstill with u held at
-1.2, delta = (G_L/m) u = -5.617 m/s^2 and err_ss = -(Ao - L Co)^-1 [0, 1]^T delta, whose second component is -3.734 m/s: the estimate
reads +3.734 m/s while the true rate is 0. Numbers: results/p3c_verification.json (observer_error).
