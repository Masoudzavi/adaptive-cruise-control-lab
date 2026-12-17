# Errata of the HW8 sources (P0)

Citation form: "HW8 report (author's copy), <section>" and "HW8 MATLAB, <file>:<line>" (no page numbers).

Status key: **reproduced** = recomputed independently in P0 by `scripts/p0_check_derived.py` or a P0 spot check;
**carried** = value taken from CLAUDE.md "Verified facts", to be re-verified by the P1 historical replay.
Cited lines are in the extracted code text (see `PRIVATE_SOURCES_INVENTORY.md`).

| ID | Where | Finding | Effect | Status |
| --- | --- | --- | --- | --- |
| E1 | HW8 MATLAB, PID script:40-42 | Overlapping masks. The brake term `(t>=t_acc & t<t_acc+t_cruise+t_dec).*a_dec` starts at t = 10 s, not 22 s, so the cruise phase is overwritten. Leader brakes from 32.7 m/s for 22 s and **reverses to -39.24 m/s** (follower -40.07 m/s). | The saved MATLAB metrics (IAE 31.56, peak \|u\| 0.9044, printed precision) belong to this profile (Python replay: IAE 31.5579). Replaying the *intended* profile instead does **not** reproduce the saved output (IAE 29.0964, peak 0.8002 in the Python replay), so the as-written profile is the one the saved results came from. | Leader profile **reproduced** (min -39.2396 m/s, peak 32.70 m/s); IAE/peak **carried** |
| E2 | HW8 MATLAB, PID script:238 and Q2 script:236 | Reduced model `e_ddot = a_A - (F_L/m) e_dot - (G_L/m) u` drops the `(F_L/m)(v_A - v_0)` term and treats `u` as an increment around `u_ref`. | Valid only near 20 m/s; the scenarios drive speeds to 81-101 m/s. | by inspection |
| E3 | HW8 MATLAB, PID script:5 vs :63 | The header comment of the MATLAB script (not the report text) gives `kD = ((2 zeta wn tau0) m - F_L)/G_L`; code uses `((2 zeta wn + tau0) m - F_L)/G_L`. Only the code reproduces the printed gains. | Documentation inconsistency. | **reproduced** (gains match to 5e-9) |
| E4 | HW8 MATLAB, PID script:116-118 | `P = -G_L/(m s^2+F_L s)` combined with `C = +PID`, then `S = 1/(1+L)`: positive feedback. As coded, characteristic roots 3.5296 (RHP), -0.3699, -0.2451. | Gang-of-Four plots are of an unstable loop. | PID **reproduced** (+3.5296) |
| E5 | Q2 :155-168 | Same sign error (`C_c` already contains `-K`, then `feedback(1, P*C)` is used). As coded, one RHP pole at +1.8631. In addition `Pss = ss(A,B,C,0)` uses the 3-state plant that already contains the integrator `eta`, while `A_c` adds a second integrator: even with the right sign there is a duplicated integrator (pole at 0). | Gang-of-Four plots are wrong twice. | **reproduced** (+1.8631; duplicate integrator seen in the same spot check) |
| E6 | HW8 MATLAB, PID script:24 and Q2 script:10; HW8 report (author's copy), section 1 (Physical model) | Gap is 15 m in the PID code, 100 m in the report text, `Delta = 180` in Q2 (declared, never used). | Three different numbers for one quantity; none affects `e`-dynamics, but physical clearance/collision statements depend on it. | by inspection |
| E7 | HW8 MATLAB, Q2 script:217 vs PID script | Q2 clamps leader speed at 0 (`if vA<0, vA=0`); the PID script does not. | Different leader physics between the two controllers; they were never compared on identical scenarios. | by inspection |
| E8 | HW8 MATLAB, both scripts | No follower no-reverse constraint. Reconstructed follower speed: PID full stop min -1.2502 m/s; Q2 stop min -2.1381 m/s (max \|e\| 4.946 m in the saved MATLAB output, 4.94574 m in the Python replay). | "Residual positive error because it cannot reverse" (PID script:215-219 text) is a comment, not a modelled constraint. | **carried** |
| E9 | HW8 report (author's copy), section 2.10 (Results, interpretation) | Text says the LQR closed-loop poles are "equal slow poles at -0.2434", over-damped. They are a complex pair -0.24343 ± 0.23709j (damping ratio 0.716), plus -26.48. The saved printout dropped the imaginary parts. | A claim of "no overshoot by over-damping" is not supported by the poles; overshoot has to be checked in simulation. | **reproduced** |
| E10 | Q2 :51-52,:57 | `Q_base` (Bryson normalisation) computed but unused. Name `alpha` means gear ratios in the PID script and the LQR scale 64 in Q2. | Naming hazard when migrating. | by inspection |
| E11 | Q2 observer | The 2-state observer assumes `a_A = 0`; during leader acceleration the estimate is biased. | Estimation error not reported in the source. | by inspection |
| E12 | Q2 :133,:145 | Gap-plot y-axis spans 7000/6000 m with a 40 m visual offset (`SEP`), PID plots use an 80 m offset (`visDelta`). | Metre-scale tracking error is invisible in those figures; plots must not be migrated as evidence. | by inspection |
| E13 | Scenarios | "Rolling traffic" is not realistic: leader peaks 32.7 m/s (PID standard), 81.75 m/s (PID rolling/stop, Q2 stop), 101.75 m/s (Q2 rolling, starts at 20 m/s and accelerates 25 s). The PID rolling target `v_target = 30` is applied to a leader starting at rest, so braking stops at 30 m/s after reaching 81.75 m/s. | Historical replay keeps these; corrected study adds realistic-speed cases as separate labelled cases. | by inspection |
| E14 | HW8 report (author's copy), section 1 (Physical model) | Brake torque -760 N·m and 18-inch wheel diameter appear in the text but in no code; brake authority is represented only by the `u` limit. `u_min` needed for -g/2 is -1.0478 (report: about -1.05). | Brake force limit unknown for the nonlinear extension. | **reproduced** (-1.0478) |
| E15 | HW8 report (author's copy), section 2.10 (Results: LQR + observer) and section 3 (conclusion) | The report itself records the LQR bump: "The automatic check returned 0 (not strictly monotone). This is due to a very small bump around the moment the actuator exits saturation", and proposes raising the weight on e or separating the double slow pole to reduce it. Its section 3 conclusion nevertheless reads "both controllers meet the no-overshoot requirement". | The report noted a small bump on leaving saturation. In the matched constant-acceleration linear test of this project the excursion opposite in sign to the peak is measured (see the requirements table): the bump is real, small, and not tied to saturation in that linear test. | **reproduced** (measured, not a rounding of the report) |

## Spot-check numbers (P0 run, 15 Dec 2026)

Measured by `scripts/p0_check_derived.py` against the reference values: all 17 comparisons PASS (largest error
3.6e-4, on `tau_bound`). Measured CARE residual (Frobenius norm of `A'P+PA-PBR^-1B'P+Q`) is **4.4e-12**, not the
8e-13 quoted in CLAUDE.md; both are numerically zero, but the norms/scalings may differ. P1 must define the
residual norm in the test and record it.

Not yet re-run in P0 (carried): saved MATLAB values IAE 31.56, peak \|u\| 0.9044, Q2 max\|e\| 4.946, reconstructed speed minima,
follower speed -40.07 m/s. These need the full replay (P1).
