# Actuator chain and signal definitions (P3C 4.2)

Every run in `site/data/runs/*.json` carries, per controller, a `chain` block on the exported time grid. All increments are relative to the
equilibrium command `u_ref` = 0.0636 (nominal 20 m/s, 2nd gear).

| Field | Meaning | Where it comes from |
|---|---|---|
| `u_req` | controller's unsaturated request | `SimResult.u_unsat` |
| `u_cmd` | limited increment, limits [-1.2, 1 - u_ref = 0.9364] (corrected levels; the historical replay keeps [-1.2, 1.0]) | `SimResult.extras["u_cmd"]`, before any actuator delay |
| `u_applied` | increment the plant received: `u_cmd` delayed by the actuator delay | `SimResult.u` |
| `u_total` | `u_ref + u_applied` | derived |
| `u_real` | realised total command: throttle capped at 1 (nonlinear plant only) | derived |
| `F_act_N` | actuator force: `min(u_real,1) * engine_gain(v)` for throttle, `u_real * brake_gain` for brake (nonlinear plant only) | `VehicleParams` |
| `F_net_N` | net force on the follower, `m * a_B` as realised by the integrator (includes the no-reverse hold at standstill) | `SimResult.extras["aB"]` |

Delay semantics: with an actuator delay the plant sees `u_cmd` shifted by the delay; with a sensor delay the controller sees the old
gap. By default the observer is fed the COMMANDED input (`observer_input="commanded"`), so a sensor delay and an actuator delay give
identical trajectories unless `observer_input="applied"` is selected. This is a modelling choice of the source scripts, kept as is.

Net force versus brake force: at the lowest command `u = -1.2` the total command is `u_ref - 1.2 = -1.1364`, the brake ACTUATOR force is
`G_L * (-1.1364) = -5319 N`, and the NET force at 20 m/s is `-5319 N - 298 N (resistance) = -5617 N`.
