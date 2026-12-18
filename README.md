# Adaptive Cruise Control Lab

**How do you control a vehicle when you don't know what the driver ahead will do next?**

An interactive exploration of vehicle dynamics, feedback control, optimal control and state estimation — from Newton's laws to Riccati equations.

Derive the mathematics. Experiment with the controllers. Explore their limitations.

Built for engineers who want to understand not just whether a control system works, but why.

<p align="center"><img src="docs/assets/hero.png" width="880" alt="The Adaptive Cruise Control Lab homepage: the title, the research question and the laboratory view in which a PID and an LQR follower keep their distance behind a leader"></p>

<p align="center">For the full interactive replay and laboratories, <a href="https://masoudzavi.github.io/adaptive-cruise-control-lab/">open the live site</a>.</p>

**[Live laboratory](https://masoudzavi.github.io/adaptive-cruise-control-lab/)** · **[Research gallery](https://masoudzavi.github.io/adaptive-cruise-control-lab/gallery.html)** · **[Release v1.0.0](https://github.com/Masoudzavi/adaptive-cruise-control-lab/releases/tag/v1.0.0)** · [Start with lesson 1](https://masoudzavi.github.io/adaptive-cruise-control-lab/lessons/lesson-01.html). The site is also in [`site/`](site/index.html) and can be run locally as described below.

- A PID designed by pole placement: gains 0.44434, 0.06836, 0.62748 from poles at −2, −0.74533 and −0.21467 s⁻¹.
- An LQR whose slow poles are a complex pair, −0.2434 ± 0.2371j, not the repeated real poles the original report described.
- In a realistic stop the PID that sees the true relative speed has a smallest bumper gap of 9.18 m, against 6.69 m and 7.35 m for the two controllers that see only the gap.

## The engineering problem

A follower car must keep a set distance behind a leader whose acceleration it cannot know. The only measurement is the gap. The controller must hold the distance, avoid overshoot, respect what the engine and brakes can deliver, and still work when the model is a little wrong. That small problem touches most of a control course: a force balance, a linearisation, a PID, an optimal controller, an observer and a frequency-domain check.

## Explore the interactive lab

The site needs no build step and no network. Serving it over HTTP is the reliable way to open it, because some browsers restrict scripts on `file://` pages:

```powershell
.venv\Scripts\python -m http.server 8000 --directory site
```

Then open `http://localhost:8000/`. Every number on the pages is drawn from generated data, and each result says which of the three model levels produced it: **Level 1** replays the original MATLAB script as written, bugs included; **Level 2** is a corrected linear model; **Level 3** is a nonlinear extension.

## What the experiments reveal

- **Pole placement fixes the gains.** Matching the closed-loop cubic to a chosen set of poles gives all three PID gains in closed form (lesson 3). Doubling the natural frequency does not quadruple the proportional gain: it grows by a factor of 2.153846, while the integral gain grows by 4.000.
- **The LQR slow poles are complex.** Damping 0.716 means a small oscillation. In the constant-acceleration linear test the LQR response has an opposite-sign excursion of 3.97 % of the peak. The report had noted a small bump on leaving saturation, which is a different, nonlinear event (erratum E15).
- **State information matters.** Same plant, limits and leader: the PID given the measured rate has an RMS distance error of 0.45 m, against 1.35 m (PID, gap only) and 1.07 m (LQR with observer). The measured-rate controller is a reference, not a matched sensing configuration, and this is one scenario.
- **The observer is biased when the model is wrong.** The rate error (true minus estimate) is at most 0.281 m/s in cruise, 2.447 m/s while the leader brakes, and −3.7342 m/s at standstill, where the held braking command cannot move a stopped car.
- **Delay is a budget.** The nominal delay margins of the ideal-rate PID, the PID with observer and the LQR with observer are 0.450 s, 0.586 s and 0.621 s (lesson 8); the margin is a statement about the nominal linear loop, not a safety limit.
- **Actuator authority decides the outcome.** In this scenario the PID collides at 0.5844 of the nominal braking or less and not at 0.5848 or more; for the LQR the bracket is 0.5584 to 0.5589. This is a local numerical transition for one scenario, not a general ranking.
- **A Lyapunov bound is not the observed decay.** The guaranteed decay time is 81.4 s against 4.11 s for the slowest pole, about 20 times more pessimistic: the bound has to hold in every direction and depends on how the states are scaled.
- **Verification found what the original replay hid.** The original script reproduces its saved output only with the leader profile as written (overlapping masks make the leader reverse, erratum E1): the PID IAE of 31.56 and the peak command 0.9044 are matched to their printed digits.

## From physics to feedback

A force balance on the follower gives an error model e″ = a_A − (F_L/m)e′ − (G_L/m)u around the operating speed. Pole placement turns three wanted poles into three gains. An LQR with an integral state minimises a quadratic cost and the Riccati equation gives its gain; the Lyapunov function V = xᵀPx turns that cost into an energy bowl. An observer rebuilds the missing relative speed from the gap alone, and the Gang of Four shows what the closed loop does to disturbances and noise at each frequency.

## 4 interactive laboratories

| Laboratory | What you can do |
| --- | --- |
| [PID and pole placement](site/labs/pid.html) | Choose the poles, read the gains, watch the disturbance response and the requirement checks |
| [LQR, Riccati and the Lyapunov ellipsoid](site/labs/lqr.html) | Change the weights, solve the Riccati equation in the browser, rotate the energy ellipsoid |
| [Observer](site/labs/observer.html) | Place the observer poles, choose what the model does not know, compare with the verified replay |
| [Gang of Four](site/labs/gof.html) | Sensitivity, loop gain, margins and a delay you can dial in, for three loops side by side |

## The learning path

10 lessons, each with 6 layers: intuition, derivation, implementation, an experiment, a research-level insight and a knowledge check with worked solutions.

| # | Lesson | Goal |
|---|---|---|
| 1 | [The ACC problem from first principles](site/lessons/lesson-01.html) | Turn "keep a safe distance behind the car in front" into one signal, e, with a sign, a unit and a requirement that can be checked. |
| 2 | [Dynamics and linearization](site/lessons/lesson-02.html) | Derive the force balance of the follower, linearise it at the operating speed, and see exactly where the linear model stops being trustworthy. |
| 3 | [From PID to pole placement](site/lessons/lesson-03.html) | Choose three closed-loop poles, compute the three PID gains that produce them, and check the report's requirements honestly: which are met and which are not. |
| 4 | [Saturation and anti-windup](site/lessons/lesson-04.html) | See what the integrator does while the input is stuck at a limit, why that makes things worse, and what a back-calculation term does about it. |
| 5 | [State-space and LQR](site/lessons/lesson-05.html) | Write the problem in state-space form with an integrator, define what LQR minimises, and read the resulting gain and poles correctly, including the claim in the source that is not true. |
| 6 | [Lyapunov and the geometry of LQR](site/lessons/lesson-06.html) | See the LQR cost as an energy bowl in state space, read V = xᵀPx as a measure of distance from the goal, and understand what the energy argument proves and what it is too pessimistic to say. |
| 7 | [Observers](site/lessons/lesson-07.html) | Estimate the rate of the gap from the gap alone, derive the exact equation that the estimation error obeys, and explain with numbers why the error grows when the model is wrong. |
| 8 | [Frequency domain and the Gang of Four](site/lessons/lesson-08.html) | Read a loop in the frequency domain: gain and phase margins, the delay margin, the four closed-loop transfer functions that actually matter, and the sign mistakes that make a Bode plot lie. |
| 9 | [A fair comparison of PID and LQR](site/lessons/lesson-09.html) | Compare two controllers without cheating: the same plant, limits, observer, step and scenario, and metrics that mean the same thing for both, including what to do when one run ends early. |
| 10 | [Robustness, failure and verification](site/lessons/lesson-10.html) | Find out where the design breaks, and why you can trust the numbers on this site: reproduce a historical bug, test the tests, and see what a delay, weaker brakes and a collision look like. |

## Research Gallery

9 figures in light and dark, each with its model level, source data and generating script ([gallery](site/gallery.html)).

<table><tr><td align="center"><a href="site/assets/gallery/lyapunov-ellipsoid-light.png"><img src="site/assets/gallery/lyapunov-ellipsoid-light.png" width="260" alt="The Lyapunov energy bowl of the LQR design"></a><br><sub>The Lyapunov energy bowl of the LQR design</sub></td>
<td align="center"><a href="site/assets/gallery/matched-comparison-light.png"><img src="site/assets/gallery/matched-comparison-light.png" width="260" alt="Matched controller comparison, realistic stop"></a><br><sub>Matched controller comparison, realistic stop</sub></td>
<td align="center"><a href="site/assets/gallery/braking-boundary-light.png"><img src="site/assets/gallery/braking-boundary-light.png" width="260" alt="Local braking boundary"></a><br><sub>Local braking boundary</sub></td></tr></table>
<p align="center"><img src="docs/assets/ellipsoid.gif" width="300" alt="Rotating Lyapunov ellipsoid"></p>

## Replay preview

<p align="center"><img src="docs/assets/replay.gif" width="640" alt="Animated replay: a PID, an LQR with observer and a PID with measured rate follow a leader that brakes to a stop"><br><sub>Nonlinear replay of the realistic stop at 15 m spacing, drawn from the simulation data in <code>site/data/runs</code>.</sub></p>

A small animated excerpt of the same simulation data, for a quick look; the interactive replay with time cursor and speed control is on the live site.

## Under the hood

- `src/acc_lab/`: the verified Python core (vehicle, controllers, observer, simulation, verification).
- `configs/*.yaml`: every parameter, each with a `source:` field.
- `scripts/`: data export, figures, site build and this README generator.
- `lessons_src/` and `lessons/`: the lesson texts and the Python scripts whose output they embed.
- `site/`: the static website and its generated data.
- `tests/`: Python tests, the JavaScript-versus-Python comparison and the browser checks.

## Reproduce the results

Use Python 3.11 or 3.12 and Node.js 22 (see `.nvmrc`). Python 3.11 installs from `requirements-py311.lock` instead. Chrome or Edge is only needed for the browser checks.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.lock
.venv\Scripts\python -m pip install --no-deps -e .
.venv\Scripts\python -m pytest
node tests/js/check_numeric.mjs
```

To regenerate everything from a clean checkout, run in this order: `scripts/p2_run.py` (experiment matrix), `scripts/p3c_verification.py` (mathematical verification), `scripts/p3_export_site_data.py` (site data), `scripts/p3e_figures.py` (figures), `scripts/p3_build_site.py` (pages), `scripts/p3e_readme.py` (this file). The full procedure, including the browser checks and the generated-artifact policy, is in [docs/REPRODUCE.md](docs/REPRODUCE.md).

## What the model does not capture

- It is a simulation-only educational project, not driver-assistance software, and it makes no safety claims. It covers one scenario family and is not a validated vehicle model. Vehicle length, brake scale and sensor models are labelled assumptions.
- The linear model is valid near 20 m/s; the nonlinear extension uses an extrapolated engine map and no gear shifting.
- The observer is the original two-state design; no variant is added.
- The measurement model provides only the spacing; real automotive sensors can also measure relative speed.
- The braking transition and the controller comparison are local results for the scenarios shown.
- The Lyapunov argument covers the unsaturated nominal loop; the region of attraction of the saturated system is not established.

## Behind the project

This project started during my MSc in Mechatronics Engineering at the University of Rome Tor Vergata, with a deceptively simple problem: keeping two moving vehicles at a constant distance.

What interested me most was the mathematics behind it — how poles shape motion, how observers recover missing information, and how optimal control balances performance against physical constraints.

I revisited my original MATLAB study to investigate its assumptions, challenge its results and turn it into the kind of interactive control-engineering resource I would have loved to have as a student.

— **Masoud Esmaeili** | Mechatronics & Robotics Engineer

## References and development notes

The analysis is the author's HW8 homework; it is cited as "HW8 report (author's copy), <section>" and "HW8 MATLAB, <file>:<line>". Private sources are not published, and short quotations are used in the [errata](docs/ERRATA.md) only as evidence. How the software was built, and what is original, generated or third-party, is explained in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md). Third-party components are listed in [THIRD_PARTY.md](THIRD_PARTY.md).

## Licence

Code: [MIT](LICENSE). Text, lessons, diagrams and figures: [CC BY 4.0](LICENSE-content). Third-party components keep their own licences.
