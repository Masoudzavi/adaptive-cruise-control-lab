"""P3E: generate README.md and its two animations from the verified data. Every number below is read from JSON; none is typed.
Animations: docs/assets/replay.gif (three controllers, realistic stop) and docs/assets/ellipsoid.gif (rotating Lyapunov level sets)."""
from __future__ import annotations

import io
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
    m = lambda k, f: R[k]["metrics"][f]  # noqa: E731
    F = J("site/data/figures.json"); L = fg.THEMES
    lessons = []
    import p3e_pages
    for x in p3e_pages.lesson_metas(): lessons.append(f'| {x["n"]} | [{x["title"]}](site/lessons/lesson-{x["n"]:02d}.html) | {x["goal"]} |')
    figtab = "\n".join(f'| [{f["title"]}](site/{f["files"]["light"]["png"]}) | {f["level"]} | `{f["sources"][0]}` | {f["lesson"]} |' for f in F)
    previews = "\n".join(f'<td align="center"><a href="site/{f["files"]["light"]["png"]}"><img src="site/{f["files"]["light"]["png"]}" width="260" alt="{f["title"]}"></a><br><sub>{f["title"]}</sub></td>' for f in F if f["id"] in ("lyapunov-ellipsoid", "matched-comparison", "braking-boundary"))
    return f'''# Adaptive Cruise Control Lab: From PID to Observer-Based Optimal Control

A follower car must hold a set distance behind a leader while measuring only the gap. This project rebuilds an individual homework (HW8 in Control of Mechanical Systems, 2024-25) by Masoud Esmaeili, MSc Mechatronics Engineering, University of Rome Tor Vergata, as a **reproducible, verified, interactive study**: a tested Python core, {C["lessons"]} lessons, {C["demos"]} interactive demonstrations, {C["labs"]} flagship laboratories and a Research Gallery. It is a **simulation-only educational project, not driver-assistance software, and makes no safety claims.**

<p align="center"><img src="docs/assets/replay.gif" width="640" alt="Animated replay: PID, LQR with observer, and PID with measured rate following a leader that brakes to a stop"><br><sub>Nonlinear replay of the realistic stop at {V["gap_short"]} m spacing (generated by <code>scripts/p3e_readme.py</code> from <code>site/data/runs</code>).</sub></p>

## Verified results

All values below are read from the generated data files by <code>scripts/p3e_readme.py</code>, and a test checks that they match.

| Result | Value |
|---|---|
| PID gains kP, kI, kD (poles −{V["pole1"]}, −{V["pole3"]}, −{V["pole2"]}) | {V["kP"]}, {V["kI"]}, {V["kD"]} |
| LQR closed-loop poles | {V["lqr_re"]} ± {V["lqr_im"]}j (damping {V["lqr_zeta"]}) and {V["lqr_fast"]} |
| Delay margin: PID ideal, PID + observer, LQR + observer | {V["dm_ideal"]} s, {V["dm_pid"]} s, {V["dm_lqr"]} s |
| Minimum bumper gap, realistic stop, {V["gap_short"]} m (PID, LQR, PID with measured rate) | {m("pid_obs","min_bumper_gap_m")} m, {m("lqr_obs","min_bumper_gap_m")} m, {m("pid_radar","min_bumper_gap_m")} m |
| RMS distance error for the same three | {m("pid_obs","rms_e_m")} m, {m("lqr_obs","rms_e_m")} m, {m("pid_radar","rms_e_m")} m |
| Braking authority below which the run collides, bracket (PID, LQR) | PID collides at {V["thr_pid"]} or less and not at {V["thr_pid_hi"]} or more; LQR collides at {V["thr_lqr"]} or less and not at {V["thr_lqr_hi"]} or more; bracket width {V["bracket_w"]} (local to this scenario) |
| Observer rate error at standstill under the lowest command | −{V["obs_stand_formula"]} m/s (true minus estimate) |
| Lyapunov decay bound vs actual slowest pole | {V["tau_bound"]} s vs {V["tau_lqr"]} s |

Two findings worth knowing: the report noted a small bump in the LQR response on leaving saturation, and in the matched constant-acceleration linear test the excursion opposite in sign is {V["opp_lqr"]} % of the peak; and the measured-rate PID beats the more sophisticated LQR on every metric of the matched run, which shows that better state information can matter more than a more sophisticated controller.

## What is inside

<table><tr>{previews}</tr></table>
<p align="center"><img src="docs/assets/ellipsoid.gif" width="300" alt="Rotating Lyapunov ellipsoid"></p>

| Layer | Where |
|---|---|
| {C["labs"]} flagship laboratories (PID and poles, LQR and Lyapunov ellipsoid, observer, Gang of Four) | `site/labs/` |
| {C["lessons"]} lessons, {C["layers"]} layers each | `site/lessons/` |
| {C["demos"]} interactive demonstrations | inside the lessons and laboratories |
| Research Gallery, {len(F)} figures, light and dark | `site/gallery.html` |
| Verified Python core | `src/acc_lab/` |
| Parameters, each with a `source:` field | `configs/*.yaml` |

### Lessons

| # | Lesson | Goal |
|---|---|---|
{chr(10).join(lessons)}

### Figures

| Figure | Model level | Data | Lesson |
|---|---|---|---|
{figtab}

## Quick start (Windows)

```powershell
py -3.12 -m venv .venv
.venv\\Scripts\\python -m pip install -e ".[test]"
.venv\\Scripts\\python -m pytest tests
start site\\index.html
```

The site is static and works from `file://`. To regenerate everything: `scripts/p3_export_site_data.py`, `scripts/p3c_verification.py`, `scripts/p3e_figures.py`, `scripts/p3_build_site.py`, `scripts/p3e_readme.py`.

## Method and limits

- Level 1 reproduces the original script as written (bugs included), Level 2 is a corrected linear model, Level 3 is a nonlinear extension. Every figure says which one it uses.
- Vehicle length, brake scale and sensor models are labelled assumptions. The braking boundary is a local finding for one scenario, not a general ranking.
- Math is typeset at build time with KaTeX 0.16.11 (MIT), vendored under `site/assets/vendor/katex` and listed in `THIRD_PARTY.md`.
- Private sources (the author's report, MATLAB files and course material) are not published. Short quotations from the author's own report and MATLAB code are used as evidence in the errata and cited as "HW8 report (author's copy), <section>" or "HW8 MATLAB, <file>:<line>".

## Provenance

The analysis is the author's own HW8 homework. The reconstruction, tests and site were prepared with AI assistance (Claude Code).

## Contribution

<!-- To be written by the author (Masoud Esmaeili). Left empty on purpose: it is not written by the assistant. -->

_Author's statement of contribution: to be added._

## Licence

Code: [MIT](LICENSE). Text, lessons, diagrams and figures: [CC BY 4.0](LICENSE-content). Third-party components keep their own licences (`THIRD_PARTY.md`). Private sources are not published and are not licensed by this repository.

## Related work

Open ACC and longitudinal-control repositories typically show either a controller or a simulator. This project's aim is different: derivations, code, verified numbers and interactive experiments in one place, with failures reported rather than hidden.
'''


if __name__ == "__main__":
    fg.OUT.mkdir(parents=True, exist_ok=True)
    replay_gif(); ellipsoid_gif()
    (ROOT / "README.md").write_text(readme(), encoding="utf8")
    print("README.md written;", [f"{p.name} {p.stat().st_size//1024} KB" for p in ASSETS.glob("*.gif")])
