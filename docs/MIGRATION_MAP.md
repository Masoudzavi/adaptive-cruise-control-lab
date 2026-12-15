# Legacy to new migration map (P0)

Legacy = HW8 MATLAB (private). New code is written from the equations, not translated line by line, and no
private file is published. Level: R = historical replay, C = corrected matched study, N = nonlinear extension.

| Legacy element (source:line) | New module (`src/acc_lab/`) | Level | Test that must exist (P1) |
| --- | --- | --- | --- |
| Engine/drag parameters (PID :14-30) | `configs/vehicle.yaml` -> `vehicle.py` | R, C, N | config loader rejects missing `source:`; null parameter raises |
| `u_ref`, `F_L`, `G_L` (PID :46-56) | `vehicle.linearise()` | R, C | equals 0.0636137 / 22.7087271 / 4681.06576; finite-difference check of dF/dv, dF/du |
| Leader profile masks (PID :33-42) | `scenarios.leader_as_written()` | R | min v = -39.24 m/s; **negative case**: intended profile must give v_end = 0 and differ |
| Leader profiles (PID :128-181, Q2 :34-47) | `scenarios.py` | R, C | piecewise-constant accel, speed continuity, stop handling |
| PID gains + AW ode (PID :58-78, :230-243) | `controllers.pid_gains()`, `controllers.PID` | R, C | gains to 1e-7, poles, saturation + AW (integrator bounded with and without AW) |
| ode45 simulation (PID :83-84) | `simulate.run(solver="rk45")` | R | IAE/peak vs saved output (carried values) |
| LQR design (Q2 :51-72) | `controllers.lqr_design()` | R, C | CARE residual (defined norm), K, poles incl. complex pair |
| Observer (Q2 :78-84) | `observer.py` | R, C | error decays with known input; **negative case**: bias under unmodelled `a_A` |
| Euler loop (Q2 :189-240) | `simulate.run(solver="euler")` | R | dt convergence; Euler vs RK45 differences are reported, not hidden |
| Metrics (PID :107-111; Q2 :179-275) | `metrics.py` | R, C | IAE, peak, time-at-saturation, t63; deadband monotonicity documented |
| Gang of Four (PID :113-124; Q2 :152-176) | `analysis.gang_of_four()` | C only | correct sign: closed-loop poles equal state-feedback poles; **negative case**: as-coded sign gives RHP pole +3.5296 / +1.8631 |
| Reconstruct follower (`vB = vA - eD`) | `simulate.py` | R, C | consistency with direct integration |
| No-reverse, brake limit, collision (absent) | `vehicle.py`, `simulate.py` | N | follower speed >= 0; collision at defined geometry; needs open questions Q3, Q4 |
| Plot code, `visDelta`, `SEP`, ylim spans (PID :25; Q2 :125-151) | not migrated | - | plots regenerated from CSV/JSON only; E12 |
| Saved figures and report text | not migrated | - | private; site text written fresh |

Out of scope by CLAUDE.md: CARLA, ROS, MPC, RL, any third-party code without a `THIRD_PARTY.md` entry.
