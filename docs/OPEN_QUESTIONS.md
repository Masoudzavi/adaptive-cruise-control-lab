# Open questions (updated at P2)

## Answered by Masoud (P2 brief)
| ID | Decision | Where it lives |
| --- | --- | --- |
| Q1 | Headline gap 100 m (report); 15 m second case; 180 m documented as unused | `configs/scenarios.yaml` `corrected_study` |
| Q3 | Default brake actuator force at the lowest command = G_L (u_ref - 1.2) = -5319 N; the NET force at 20 m/s is -5617 N after 298 N resistance (both derived; P3C corrected the earlier wording that called -5617 N the brake force); report -760 N m with an assumed 0.32 m radius (-2375 N) as a labelled "insufficient braking" case | `configs/vehicle.yaml` `actuator` |
| Q4 | Vehicle length 4.5 m, minimum standstill gap 2 m (assumed); collision = bumper gap <= 0, separate flag for gap < 2 m | `configs/scenarios.yaml` |
| Q5 | Realistic case: leader 20 -> 30 m/s at +1.0 m/s^2, braking -3 m/s^2 (assumed) | `configs/scenarios.yaml` `realistic` |
| Q6 | Private GitHub repository to be created by Masoud; branches are pushed only after confirmation | nothing pushed |

## Still open
| ID | Question | Currently |
| --- | --- | --- |
| Q2 | Which report version was submitted for grading? Asked three times; every reply contained an unfilled placeholder. TREATED AS UNKNOWN (per Masoud's instruction): the site cites "HW8 report (author's copy)" with no page numbers (a test enforces it). | `source:` strings in configs still carry page numbers; the site strips them |
| Q5a | Timings t_start 5 s, t_brake 45 s, horizon 70 s CONFIRMED by Masoud (P2 review). `rolling_floor` 20 m/s CONFIRMED (P3b review) | `scenarios.yaml` `rolling_floor` |
| Q7 | Radar noise level and the delay values are not known; the robustness sweeps use labelled grids (`configs/study.yaml`, source `assumed`) | grids: noise 0.05-0.5 m, delays 0.1-0.4 s, mass 0.8-1.5, Cd 0.5-2.0, brake gain 0.35-0.7 |
| Q8 | The PID source limit was +-1.2; the matched study uses [-1.2, 1.0] for both controllers (the Q2 limit). Acceptable? | applied |
