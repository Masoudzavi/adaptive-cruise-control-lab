# P3a design proposal: website and lessons

Status: proposal for review. Nothing is built. The wireframes are grey static HTML (open `docs/p3a/wireframes/index.html`);
screenshots at 390, 768 and 1440 px are in `docs/p3a/img/`. Wireframes contain no real numbers.

## 0. Principles (from the project rules)
- Every number, table and chart on the site is read from generated files in `data/`. No hand-typed figures in HTML or lessons.
- Static site on GitHub Pages: plain HTML, CSS and a small amount of vanilla JS, no build chain beyond one Python script
  (`scripts/p3_build_site.py`). Charts are SVG drawn by JS from JSON/CSV. The browser **replays precomputed runs**; it does not
  re-implement the simulator (a second implementation would be a second thing to verify).
- Every page that shows a result carries a level banner: Level 1 historical replay, Level 2 corrected linear, Level 3 nonlinear.
  Assumed parameters are tagged "assumed" next to the value; unknown ones are absent.
- Private sources never enter `site/`. The build script reads only `results/`, `configs/`, `docs/ERRATA.md`, `docs/generated/`.
  A CI/test check fails the build if the site folder contains the strings `private_sources`, the student ID, or any `.mlx/.docx/.pdf`.
- Honest scope on every footer: simulation-only, not ADAS software, no safety claims. Contribution section is Masoud's to write.

## 1. Site map
| Page | Purpose | Level shown |
| --- | --- | --- |
| Home | What this is, three entry cards, headline provenance | all, labelled |
| Lab | Pick a run, watch lanes + charts with a shared time cursor | 2 and 3 |
| Frequency | Gang of Four, loop Bode, pole map, margins, conditional stability | 2 (linear at 20 m/s) |
| Replay and errata | Original equations as written vs intended, E1-E14 | 1 |
| Robustness | Parameter sweeps, braking authority, collisions | 3 |
| Lessons (10) | Tutorial with runnable examples | mixed, labelled |
| Method | Gates, tests, provenance, parameter sources, limits, credits | n/a |

Navigation: one header nav on every page, skip link first, current page marked `aria-current`.

## 2. Page wireframes
`home.html`, `lab.html`, `frequency.html`, `replay.html`, `robustness.html`, `lessons.html` (index + lesson template), `method.html`.
Layout: single column below 600 px, two columns from 600, three for card rows from 900. Controls are at least 44 px tall.

## 3. Charts and the exact data each uses
Palette: the validated dataviz slots (blue `#257de0`, orange `#f47230`, aqua `#00b894`), line style as secondary encoding, 2 px lines,
markers at least 8 px with a white ring. The palette validator is re-run in P3b and its output stored in `docs/generated/`.

| # | Chart | Page | Source file and columns | New export needed |
| --- | --- | --- | --- | --- |
| C1 | Lane animation (leader and follower lanes) | Lab | `matrix_timeseries.csv`: run_id, t, vA, vB, bumper_gap (positions integrated client-side from speeds is **not** allowed; export xA, xB) | add xA, xB to the time-series export (decimation 0.25 s already used) |
| C2 | e(t) | Lab | `matrix_timeseries.csv`: t, e per run_id | none |
| C3 | u(t) with limits | Lab | `matrix_timeseries.csv`: t, u; limits from `configs/study.yaml` | write limits into `data/runs/index.json` |
| C4 | Speeds with top-speed line | Lab | `matrix_timeseries.csv`: t, vA, vB; top speed from `results/top_speed.json` | `top_speed.json` (written by the rerun in progress) |
| C5 | Bumper gap with 2 m and 0 m lines | Lab | `matrix_timeseries.csv`: t, bumper_gap; thresholds from `configs/scenarios.yaml` | none |
| C6 | Metrics table (also the text alternative) | Lab | `matrix_summary.csv` all columns | none |
| C7 | Gang of Four, 4 panels | Frequency | `gof_frequency_response.csv`: controller, omega_rad_s, abs_S, abs_T, abs_PS, abs_CS | none |
| C8 | Loop Bode with margin markers | Frequency | needs L(jw): magnitude, phase | `loop_frequency_response.csv` |
| C9 | Pole map | Frequency | closed-loop poles per controller | `poles.json` |
| C10 | Margins table | Frequency | `margins.json` (Ms, Mt, k_min, PM, w_gc, delay margin) | none |
| C11 | Leader and follower speed, historical replay vs intended | Replay | replay time series | `replay_timeseries.csv` |
| C12 | Saved vs replayed gates table | Replay, Method | `docs/generated/p1_gates.md` content | `gates.json` from `p1_gates.py` |
| C13 | Robustness small multiples (mass, drag, noise, loop delay, braking) | Robustness | `robustness_aggregate.csv`: category, param, value, scenario, gap, controller, worst_min_bumper_gap_m, worst_max_abs_e_m, mean_iae_m_s, collisions | none |
| C14 | Source-style profiles vs top speed | Replay or Robustness | `matrix_summary.csv` (leader_max_speed_mps, follower_max_speed_mps, max_abs_e_m) + `top_speed.json` | `top_speed.json` |
| C15 | Test and gate counts | Method | pytest run | `tests.json` |

Each chart has a "show data table" toggle that renders the same rows it draws. Hover and keyboard share one time cursor on the Lab page.

## 4. Lesson outline (ten lessons)
Each lesson: goal, prerequisites, about 15 min, level label, short text, one generated figure, one runnable `lessons/lesson_NN.py`
whose printed output is captured by the build into the page, two or three check questions (answers without numbers or generated).
1. Following at a constant distance (the error variable, sign convention)
2. From force to a linear model (linearisation at 20 m/s; u_ref, F_L, G_L from `configs/`)
3. PID by pole placement (the gain mapping, the three poles)
4. Saturation and anti-windup (back-calculation, what happens without it)
5. LQR with integral action (Q, R, the complex pole pair; the report's "equal poles" claim is wrong, E-entry)
6. An observer from the gap alone (rate estimation, observer poles)
7. Frequency domain and margins (correct sign, conditional stability, delay margin)
8. A fair comparison (matched plant, limits, profile, solver; why the original comparison was not matched)
9. Robustness (sweeps, braking authority, collisions, delay equivalence and its observer-input caveat)
10. Replay, errata and testing control code (negative tests, mutation checks, the top-speed ceiling)

Top-speed explanation appears in lessons 9 and 10, on the Replay page and on Method: the nonlinear plant at full throttle in 2nd gear has net
force +229.8 N at 40 m/s and -503.7 N at 42 m/s (top speed 40.64 m/s, extrapolated torque curve, no shifting). The source-style profiles
(leader 32.7 to 101.75 m/s) exceed it, so the follower saturates and falls 1.5 to 2.5 km behind; the linear plant has no such ceiling.
Delay notes: sensor and actuator delay coincide only because the observer is fed the commanded input; an observer fed the applied input differs.

## 5. Accessibility plan
- WCAG 2.2 AA target. Semantic landmarks, one h1 per page, skip link, visible focus ring, no focus traps.
- Colour is never the only encoding: line style, markers, direct labels plus legend, text and icon for collision/close-gap status.
- Every chart has a text summary above it, a data-table toggle, and an SVG `role="img"` with `aria-labelledby`; the metrics table is the full alternative.
- Lab keyboard: Space play/pause, arrow keys step the scrubber by 0.25 s, Home/End, all controls reachable by Tab; scrubber is a native `input[type=range]` with a `aria-valuetext` in seconds.
- `prefers-reduced-motion`: animation off by default, scrubber remains. No autoplay.
- Light and dark themes from validated palettes (selected, not inverted); forced-colors and print fall back to line style and texture.
- Equations in MathML with a plain-text form; tap targets at least 44 px; text reflows at 320 px and 200 % zoom; no horizontal scroll except data tables inside a labelled scroll region.
- Checks in P3b: automated axe run on every page, keyboard-only walkthrough, 390/768/1440 px screenshots, contrast check of the palette.

## 6. Data pipeline for P3b
`scripts/p3_export_site_data.py` copies/derives into `site/data/`: runs split per run_id as JSON (so the Lab loads one run at a time),
`manifest.json` (commit hash, config hashes, package versions), `gates.json`, `tests.json`, `poles.json`, `loop_frequency_response.csv`,
`replay_timeseries.csv`, `top_speed.json`. A test asserts every number shown by a page template exists in `site/data/` (no literals).
The site build records the commit hash; the build fails on a dirty tree.

## 7. Decisions I need from you at this STOP
1. Hosting: GitHub Pages from a `site/` folder via an Actions workflow on the private repo first (Pages on private repos needs a paid plan), or a public repo only at release? Nothing is pushed yet (Q6).
2. Lab: precomputed runs only (recommended), or also a live in-browser simulator of the linear model? Live adds a second implementation to verify.
3. Lesson depth: about 15 minutes each as above, or shorter?
4. Q2 is still unanswered (both replies contained the unfilled placeholder). The report-citation wording on Replay and Method waits for it.
5. `rolling_floor` (rolling braking returns to 20 m/s) is still marked "assumed, confirm".
6. Visual identity: neutral grey/white with the three chart colours (proposed), or do you want a different look?

## 8. Out of scope for P3
Publishing, tags, merging, pushing, any live deployment. P4 only on your explicit approval.
