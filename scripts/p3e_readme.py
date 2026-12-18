"""P3E: generate README.md and its two animations from the verified data. Every number below is read from JSON; none is typed.
Animations: docs/assets/replay.gif (three controllers, realistic stop) and docs/assets/ellipsoid.gif (rotating Lyapunov level sets)."""
from __future__ import annotations

import io
import re
import json
import pathlib
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import p3d_build as d3  # noqa: E402
import facts  # noqa: E402
import p3e_figures as fg  # noqa: E402

ASSETS = ROOT / "docs" / "assets"
J = lambda p: json.loads((ROOT / p).read_text(encoding="utf8"))  # noqa: E731


def to_gif(frames, path, ms):
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=ms, loop=0, optimize=True, disposal=2)


def grab(fig, dpi):
    b = io.BytesIO(); fig.savefig(b, format="png", dpi=dpi); plt.close(fig); b.seek(0)
    return Image.open(b).convert("P", palette=Image.ADAPTIVE, colors=96)


def replay_gif():
    c = fg.style("light"); col = fg.colors(c)
    run = J("site/data/runs/nonlinear__realistic_stop__gap15.json"); C = run["controllers"]
    names = {"pid_obs": "PID, gap only", "lqr_obs": "LQR + observer", "pid_radar": "PID, measured rate (reference)"}
    t = np.array(run["t"]); idx = list(range(0, len(t), 5)) + [len(t) - 1]; frames = []
    for i in idx:
        fig, ax = plt.subplots(3, 1, figsize=(7.2, 3.6), sharex=True)
        for a, k in zip(ax, names):
            xA, xB = C[k]["xA"][i], C[k]["xB"][i]
            a.set_ylim(-0.7, 2.1); a.set_yticks([]); a.grid(False); a.spines[["left", "bottom"]].set_visible(False)
            a.add_patch(FancyBboxPatch((xA - 4.5, -0.55), 4.5, 1.1, boxstyle="round,pad=0.02,rounding_size=0.5", fc=col["leader"], ec="none"))
            a.add_patch(FancyBboxPatch((xB - 4.5, -0.55), 4.5, 1.1, boxstyle="round,pad=0.02,rounding_size=0.5", fc=col[k], ec="none"))
            a.text(0.01, 0.97, f'{names[k]}   gap {C[k]["bumper_gap"][i]:5.1f} m   speed {C[k]["vB"][i]:4.1f} m/s', transform=a.transAxes, fontsize=9, va="top", color=c["ink"])
            a.set_xlim(xB - 40 if False else min(C[kk]["xB"][i] for kk in names) - 30, max(C[kk]["xA"][i] for kk in names) + 12)
        ax[-1].set_xlabel(f"position [m]     t = {t[i]:4.1f} s   (leader grey; realistic stop, {run['gap_m']:g} m spacing, nonlinear model)", fontsize=8.5)
        fig.tight_layout(); frames.append(grab(fig, 70))
    ASSETS.mkdir(parents=True, exist_ok=True); to_gif(frames, ASSETS / "replay.gif", 70)


def ellipsoid_gif():
    frames = []
    M = J("site/data/model.json"); P = np.array(M["lqr"]["P"]); lam, V = np.linalg.eigh(P); c0 = float(np.array([4, 2, 6]) @ P @ np.array([4, 2, 6]))
    c = fg.style("light")
    for az in np.linspace(-70, 290, 48, endpoint=False):
        fig = plt.figure(figsize=(4.4, 4.0)); ax = fig.add_subplot(111, projection="3d"); ax.computed_zorder = False
        u, v = np.meshgrid(np.linspace(0, 2 * np.pi, 40), np.linspace(0, np.pi, 20)); S = np.stack([np.cos(u) * np.sin(v), np.sin(u) * np.sin(v), np.cos(v)])
        for frac, al in ((1, .2), (.4, .14)):
            X = np.einsum("ij,jkl->ikl", V, (np.sqrt(c0 * frac / lam))[:, None, None] * S)
            ax.plot_surface(X[0], X[1], X[2], color=c["s1"], alpha=al, linewidth=0, zorder=1)
        ax.view_init(elev=22, azim=az); lim = 17; ax.set_xlim(-lim, lim); ax.set_ylim(-lim, lim); ax.set_zlim(-lim, lim)
        ax.set_xlabel("e"); ax.set_ylabel("ė"); ax.set_zlabel("η"); ax.set_title("V = xᵀPx level sets", fontsize=10)
        fig.tight_layout(); frames.append(grab(fig, 60))
    to_gif(frames, ASSETS / "ellipsoid.gif", 90)


def readme():
    C = facts.counts(); V = d3.values(); R = J("site/data/runs/nonlinear__realistic_stop__gap15.json")["controllers"]
    m = lambda k, f: f"{R[k]['metrics'][f]:.2f}"  # noqa: E731
    F = J("site/data/figures.json")
    gates = [g for g in J("docs/generated/p1_gates.json") if "saved MATLAB" in g["gate"]]
    g_iae = next(g["reference"] for g in gates if "IAE" in g["gate"]); g_peak = next(g["reference"] for g in gates if "peak" in g["gate"])
    import p3e_pages
    lessons = "\n".join(f'| {x["n"]} | [{x["title"]}](site/lessons/lesson-{x["n"]:02d}.html) | {x["goal"]} |' for x in p3e_pages.lesson_metas())
    previews = "\n".join(f'<td align="center"><a href="site/{f["files"]["light"]["png"]}"><img src="site/{f["files"]["light"]["png"]}" width="260" alt="{f["title"]}"></a><br><sub>{f["title"]}</sub></td>' for f in F if f["id"] in ("lyapunov-ellipsoid", "matched-comparison", "braking-boundary"))
    node = (ROOT / ".nvmrc").read_text(encoding="utf8").strip()
    PORT = 8000
    pyv = " or ".join(re.findall(r"\"(3\.\d+)\"", re.search(r"python: \[(.*?)\]", (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf8")).group(1)))
    ob = {k: V[k] for k in ("obs_cruise", "obs_brake", "obs_stand")}
    return f'''# Adaptive Cruise Control Lab

**How do you control a vehicle when you don't know what the driver ahead will do next?**

An interactive exploration of vehicle dynamics, feedback control, optimal control and state estimation — from Newton's laws to Riccati equations.

Derive the mathematics. Experiment with the controllers. Explore their limitations.

Built for engineers who want to understand not just whether a control system works, but why.

<p align="center"><img src="docs/assets/hero.png" width="880" alt="The Adaptive Cruise Control Lab homepage: the title, the research question and the laboratory view in which a PID and an LQR follower keep their distance behind a leader"></p>

<p align="center">For the full interactive replay and laboratories, <a href="https://masoudzavi.github.io/adaptive-cruise-control-lab/">open the live site</a>.</p>

**[Live laboratory](https://masoudzavi.github.io/adaptive-cruise-control-lab/)** · **[Research gallery](https://masoudzavi.github.io/adaptive-cruise-control-lab/gallery.html)** · **[Release v1.0.0](https://github.com/Masoudzavi/adaptive-cruise-control-lab/releases/tag/v1.0.0)** · [Start with lesson 1](https://masoudzavi.github.io/adaptive-cruise-control-lab/lessons/lesson-01.html). The site is also in [`site/`](site/index.html) and can be run locally as described below.

- A PID designed by pole placement: gains {V["kP"]}, {V["kI"]}, {V["kD"]} from poles at −{V["pole1"]}, −{V["pole3"]} and −{V["pole2"]} s⁻¹.
- An LQR whose slow poles are a complex pair, {V["lqr_re"]} ± {V["lqr_im"]}j, not the repeated real poles the original report described.
- In a realistic stop the PID that sees the true relative speed has a smallest bumper gap of {m("pid_radar","min_bumper_gap_m")} m, against {m("pid_obs","min_bumper_gap_m")} m and {m("lqr_obs","min_bumper_gap_m")} m for the two controllers that see only the gap.

## The engineering problem

A follower car must keep a set distance behind a leader whose acceleration it cannot know. The only measurement is the gap. The controller must hold the distance, avoid overshoot, respect what the engine and brakes can deliver, and still work when the model is a little wrong. That small problem touches most of a control course: a force balance, a linearisation, a PID, an optimal controller, an observer and a frequency-domain check.

## Explore the interactive lab

The site needs no build step and no network. Serving it over HTTP is the reliable way to open it, because some browsers restrict scripts on `file://` pages:

```powershell
.venv\\Scripts\\python -m http.server {PORT} --directory site
```

Then open `http://localhost:{PORT}/`. Every number on the pages is drawn from generated data, and each result says which of the three model levels produced it: **Level 1** replays the original MATLAB script as written, bugs included; **Level 2** is a corrected linear model; **Level 3** is a nonlinear extension.

## What the experiments reveal

- **Pole placement fixes the gains.** Matching the closed-loop cubic to a chosen set of poles gives all three PID gains in closed form (lesson 3). Doubling the natural frequency does not quadruple the proportional gain: it grows by a factor of {V["kP_ratio"]}, while the integral gain grows by {V["kI_ratio"]}.
- **The LQR slow poles are complex.** Damping {V["lqr_zeta"]} means a small oscillation. In the constant-acceleration linear test the LQR response has an opposite-sign excursion of {V["opp_lqr"]} % of the peak. The report had noted a small bump on leaving saturation, which is a different, nonlinear event (erratum E15).
- **State information matters.** Same plant, limits and leader: the PID given the measured rate has an RMS distance error of {m("pid_radar","rms_e_m")} m, against {m("pid_obs","rms_e_m")} m (PID, gap only) and {m("lqr_obs","rms_e_m")} m (LQR with observer). The measured-rate controller is a reference, not a matched sensing configuration, and this is one scenario.
- **The observer is biased when the model is wrong.** The rate error (true minus estimate) is at most {ob["obs_cruise"]} m/s in cruise, {ob["obs_brake"]} m/s while the leader brakes, and −{V["obs_stand_formula"]} m/s at standstill, where the held braking command cannot move a stopped car.
- **Delay is a budget.** The nominal delay margins of the ideal-rate PID, the PID with observer and the LQR with observer are {V["dm_ideal"]} s, {V["dm_pid"]} s and {V["dm_lqr"]} s (lesson 8); the margin is a statement about the nominal linear loop, not a safety limit.
- **Actuator authority decides the outcome.** In this scenario the PID collides at {V["thr_pid"]} of the nominal braking or less and not at {V["thr_pid_hi"]} or more; for the LQR the bracket is {V["thr_lqr"]} to {V["thr_lqr_hi"]}. This is a local numerical transition for one scenario, not a general ranking.
- **A Lyapunov bound is not the observed decay.** The guaranteed decay time is {V["tau_bound"]} s against {V["tau_lqr"]} s for the slowest pole, about {V["tau_ratio"]} times more pessimistic: the bound has to hold in every direction and depends on how the states are scaled.
- **Verification found what the original replay hid.** The original script reproduces its saved output only with the leader profile as written (overlapping masks make the leader reverse, erratum E1): the PID IAE of {g_iae} and the peak command {g_peak} are matched to their printed digits.

## From physics to feedback

A force balance on the follower gives an error model e″ = a_A − (F_L/m)e′ − (G_L/m)u around the operating speed. Pole placement turns three wanted poles into three gains. An LQR with an integral state minimises a quadratic cost and the Riccati equation gives its gain; the Lyapunov function V = xᵀPx turns that cost into an energy bowl. An observer rebuilds the missing relative speed from the gap alone, and the Gang of Four shows what the closed loop does to disturbances and noise at each frequency.

## {C["labs"]} interactive laboratories

| Laboratory | What you can do |
| --- | --- |
| [PID and pole placement](site/labs/pid.html) | Choose the poles, read the gains, watch the disturbance response and the requirement checks |
| [LQR, Riccati and the Lyapunov ellipsoid](site/labs/lqr.html) | Change the weights, solve the Riccati equation in the browser, rotate the energy ellipsoid |
| [Observer](site/labs/observer.html) | Place the observer poles, choose what the model does not know, compare with the verified replay |
| [Gang of Four](site/labs/gof.html) | Sensitivity, loop gain, margins and a delay you can dial in, for three loops side by side |

## The learning path

{C["lessons"]} lessons, each with {C["layers"]} layers: intuition, derivation, implementation, an experiment, a research-level insight and a knowledge check with worked solutions.

| # | Lesson | Goal |
|---|---|---|
{lessons}

## Research Gallery

{C["figures"]} figures in light and dark, each with its model level, source data and generating script ([gallery](site/gallery.html)).

<table><tr>{previews}</tr></table>
<p align="center"><img src="docs/assets/ellipsoid.gif" width="300" alt="Rotating Lyapunov ellipsoid"></p>

## Replay preview

<p align="center"><img src="docs/assets/replay.gif" width="640" alt="Animated replay: a PID, an LQR with observer and a PID with measured rate follow a leader that brakes to a stop"><br><sub>Nonlinear replay of the realistic stop at {V["gap_short"]} m spacing, drawn from the simulation data in <code>site/data/runs</code>.</sub></p>

A small animated excerpt of the same simulation data, for a quick look; the interactive replay with time cursor and speed control is on the live site.

## Under the hood

- `src/acc_lab/`: the verified Python core (vehicle, controllers, observer, simulation, verification).
- `configs/*.yaml`: every parameter, each with a `source:` field.
- `scripts/`: data export, figures, site build and this README generator.
- `lessons_src/` and `lessons/`: the lesson texts and the Python scripts whose output they embed.
- `site/`: the static website and its generated data.
- `tests/`: Python tests, the JavaScript-versus-Python comparison and the browser checks.

## Reproduce the results

Use Python {pyv} and Node.js {node} (see `.nvmrc`). Python {pyv.split(' or ')[0]} installs from `requirements-py311.lock` instead. Chrome or Edge is only needed for the browser checks.

```powershell
py -3.12 -m venv .venv
.venv\\Scripts\\python -m pip install -r requirements.lock
.venv\\Scripts\\python -m pip install --no-deps -e .
.venv\\Scripts\\python -m pytest
node tests/js/check_numeric.mjs
```

To regenerate everything from a clean checkout, run in this order: `scripts/p2_run.py` (experiment matrix), `scripts/p3c_verification.py` (mathematical verification), `scripts/p3_export_site_data.py` (site data), `scripts/p3e_figures.py` (figures), `scripts/p3_build_site.py` (pages), `scripts/p3e_readme.py` (this file). The full procedure, including the browser checks and the generated-artifact policy, is in [docs/REPRODUCE.md](docs/REPRODUCE.md).

## What the model does not capture

- It is a simulation-only educational project, not driver-assistance software, and it makes no safety claims. It covers one scenario family and is not a validated vehicle model. Vehicle length, brake scale and sensor models are labelled assumptions.
- The linear model is valid near {V["vlin"]} m/s; the nonlinear extension uses an extrapolated engine map and no gear shifting.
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
'''


if __name__ == "__main__":
    fg.OUT.mkdir(parents=True, exist_ok=True)
    replay_gif(); ellipsoid_gif()
    (ROOT / "README.md").write_text(readme(), encoding="utf8")
    print("README.md written;", [f"{p.name} {p.stat().st_size//1024} KB" for p in ASSETS.glob("*.gif")])
