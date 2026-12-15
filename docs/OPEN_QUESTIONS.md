# Open questions (updated at P2)

## Answered by Masoud (P2 brief)
| ID | Decision | Where it lives |
| --- | --- | --- |
| Q1 | Headline gap 100 m (report); 15 m second case; 180 m documented as unused | `configs/scenarios.yaml` `corrected_study` |
| Q3 | Default brake force limit -1.2 G_L = -5617 N (derived); report -760 N m with an assumed 0.32 m radius (-2375 N) as a labelled "insufficient braking" case | `configs/vehicle.yaml` `actuator` |
| Q4 | Vehicle length 4.5 m, minimum standstill gap 2 m (assumed); collision = bumper gap <= 0, separate flag for gap < 2 m | `configs/scenarios.yaml` |
| Q5 | Realistic case: leader 20 -> 30 m/s at +1.0 m/s^2, braking -3 m/s^2 (assumed) | `configs/scenarios.yaml` `realistic` |
| Q6 | Private GitHub repository to be created by Masoud; branches are pushed only after confirmation | nothing pushed |

## Still open
| ID | Question | Currently |
| --- | --- | --- |
| Q2 | Which report version was submitted for grading? The reply contained the unfilled placeholder "<PDF or DOCX - fill in>" | `source: HW8 report p.n` still cites the Sep 2025 PDF |
| Q5a | Realistic profile timings are not in the answer: start of acceleration t = 5 s, start of braking t = 45 s (30 s cruise at 30 m/s), horizon 70 s, "rolling" braking back to 20 m/s | assumed, flagged `QUESTION: confirm` in `scenarios.yaml` |
| Q7 | Radar noise level and the delay values are not known; the robustness sweeps use labelled grids (`configs/study.yaml`, source `assumed`) | grids: noise 0.05-0.5 m, delays 0.1-0.4 s, mass 0.8-1.5, Cd 0.5-2.0, brake gain 0.35-0.7 |
| Q8 | The PID source limit was +-1.2; the matched study uses [-1.2, 1.0] for both controllers (the Q2 limit). Acceptable? | applied |
