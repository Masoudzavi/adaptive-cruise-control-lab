"""P3E: the scientific figure set. One consistent style, generated from verified data only (no hand-typed numbers).

Writes site/assets/gallery/<id>-light.svg|png and -dark.svg|png and site/data/figures.json (the inventory the Research Gallery is built from).
Sources: site/data/*.json, results/*.json (all produced by the verified Python core). Run after scripts/p3_export_site_data.py.
"""
from __future__ import annotations

import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "site" / "assets" / "gallery"
J = lambda p: json.loads((ROOT / p).read_text(encoding="utf8"))  # noqa: E731

THEMES = {
    "light": dict(bg="#ffffff", ink="#0f1b2d", ink2="#4a586b", grid="#e3e8ef", axis="#aab4c3", s1="#257de0", s2="#d9570f", s3="#00977a", leader="#5c6b80", bad="#b3261e", good="#006c10", warn="#8a5a00"),
    "dark": dict(bg="#111c2e", ink="#e9eef6", ink2="#9fb0c6", grid="#25324a", axis="#41526e", s1="#338ced", s2="#e76624", s3="#00a888", leader="#a6b4c8", bad="#ff8a80", good="#53c556", warn="#f2b84b"),
}
FIGS: list[dict] = []


def style(th):
    c = THEMES[th]
    plt.rcParams.update({"figure.facecolor": c["bg"], "axes.facecolor": c["bg"], "savefig.facecolor": c["bg"], "axes.edgecolor": c["axis"], "axes.labelcolor": c["ink"], "text.color": c["ink"],
                         "xtick.color": c["ink2"], "ytick.color": c["ink2"], "grid.color": c["grid"], "grid.linewidth": 0.8, "axes.grid": True, "axes.spines.top": False, "axes.spines.right": False,
                         "font.family": "DejaVu Sans", "font.size": 10.5, "axes.titlesize": 11.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "legend.frameon": False,
                         "svg.fonttype": "none", "svg.hashsalt": "acc-lab-figures-v1", "axes.axisbelow": True, "lines.solid_capstyle": "round"})
    return c


def save(fig, fid, th):
    for ext in ("svg", "png"):
        # byte-reproducible: fixed hash salt (rcParams), no creation date in the SVG, no Software tag in the PNG
        meta = {"Date": None, "Creator": "acc-lab"} if ext == "svg" else {"Software": None}
        fig.savefig(OUT / f"{fid}-{th}.{ext}", dpi=170 if ext == "png" else None, bbox_inches="tight", pad_inches=0.12, metadata=meta)
    plt.close(fig)


def extra(fid):
    """Configuration, units and limitations of each figure (numbers come from site/data/constants.json, never typed)."""
    K = J("site/data/constants.json")
    gap, v0 = f"{K['gap_short_m']:g} m", f"{K['v_lin_mps']:g} m/s"
    E = {
        "lyapunov-ellipsoid": ("Level 2 closed loop with the design weights; starting state e, de/dt, eta = (4, 2, 6); no saturation, no disturbance.", "e in m, de/dt in m/s, eta in m s; V is the remaining optimal cost (dimensionless weights).",
                               "Nominal unsaturated linear loop only. The level sets are coordinate dependent: rescaling a state changes P. The region of attraction of the saturated system is not established."),
        "matched-comparison": (f"Nonlinear plant, realistic stop, desired spacing {gap}, default brake gain, no noise or delay; the controllers share plant, limits and leader.", "speed in m/s, gap in m, error e in m, time in s.",
                               "One scenario. The measured-rate PID sees the relative speed and is an informational reference, not a matched sensing configuration."),
        "gang-of-four": (f"Level 2 linear loops at the {v0} operating point, nominal parameters, correct feedback sign.", "frequency in rad/s; magnitudes are gains (dimensionless for S and T).", "Nominal linear loops: no saturation, delay, sampling or model error."),
        "poles-and-delay-margins": (f"Level 2 nominal linear loops at {v0}.", "poles in 1/s; delay margin in s.", "The delay margin is a nominal stability statement, not a safety limit; it ignores saturation, noise and sampling."),
        "observer-error": ("Nonlinear verified run (LQR + observer, realistic stop) and its phases.", "error = true rate minus estimate, in m/s; time in s.", "The two-state observer of the original design; no variant is shown. Phase boundaries are those of this run."),
        "anti-windup": ("Nonlinear plant, source-style over-speed profile, with and without back-calculation.", "u is the command increment (dimensionless), eta in m s, e in m, time in s.", "One profile; the leader outruns the follower's top speed, so a lag remains that no controller can remove."),
        "lqr-weight-sweep": ("Nonlinear plant, realistic stop, weight scale on the state cost varied, same R.", "IAE in m s, pole magnitude in 1/s, peak command dimensionless.", "A sweep of one weight family on one scenario; it does not show that the weighting is optimal."),
        "braking-boundary": (f"Nonlinear plant, realistic stop, desired spacing {gap}; brake authority scaled from the default; crosses mark runs that end in a collision.", "scale is a fraction of the default brake gain; gap in m.", "A local, scenario-dependent numerical transition inside the scanned interval; it implies nothing outside it."),
        "requirements": ("Level 2 linear loops, constant leader acceleration, both ends of the stated interval.", "time constants in s; excursion as a percentage of the peak.", "Peak-to-37 % is the Q2 script's operational definition adopted here; the modal time constant is a different quantity."),
    }
    c, u, l = E[fid]
    return {"configuration": c, "units": u, "limitations": l}


def register(fid, title, caption, how, level, sources, lesson, lab=None, script="scripts/p3e_figures.py"):
    FIGS.append(dict(id=fid, title=title, caption=caption, how_to_read=how, level=level, sources=sources, lesson=lesson, lab=lab, script=script, **extra(fid),
                     files={t: {e: f"assets/gallery/{fid}-{t}.{e}" for e in ("svg", "png")} for t in THEMES}))


def colors(c):
    return {"pid_obs": c["s1"], "lqr_obs": c["s2"], "pid_radar": c["s3"], "leader": c["leader"]}


# ---------------------------------------------------------------- figures
def fig_comparison(th):
    c = style(th); col = colors(c); run = J("site/data/runs/nonlinear__realistic_stop__gap15.json")
    names = {"pid_obs": "PID, gap only", "lqr_obs": "LQR + observer", "pid_radar": "PID, measured rate"}
    fig, ax = plt.subplots(3, 1, figsize=(8.2, 7.2), sharex=True, gridspec_kw={"height_ratios": [1, 1.2, 1]})
    ax[0].plot(run["t"], run["leader"]["vA"], color=col["leader"], lw=2.2, label="leader")
    for k, v in run["controllers"].items():
        ax[0].plot(v["t"], v["vB"], color=col[k], lw=1.8, ls={"pid_obs": "-", "lqr_obs": "--", "pid_radar": ":"}[k], label=names[k])
        ax[1].plot(v["t"], v["bumper_gap"], color=col[k], lw=1.8, ls={"pid_obs": "-", "lqr_obs": "--", "pid_radar": ":"}[k])
        ax[2].plot(v["t"], v["e"], color=col[k], lw=1.8, ls={"pid_obs": "-", "lqr_obs": "--", "pid_radar": ":"}[k])
    ax[0].set_ylabel("speed [m/s]"); ax[1].set_ylabel("bumper gap [m]"); ax[2].set_ylabel("distance error e [m]"); ax[2].set_xlabel("time [s]"); ax[2].axhline(0, color=c["ink2"], lw=1)
    ax[0].legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.28), fontsize=9.5)
    ax[1].axhline(0, color=c["bad"], lw=1.2, ls="--"); ax[1].text(1, 0.6, "collision: bumper gap = 0", color=c["bad"], fontsize=9)
    fig.suptitle("Matched controllers, realistic stop, 15 m spacing (Level 3, nonlinear)", x=0.01, ha="left", fontsize=12.5, fontweight="bold", y=1.0)
    fig.tight_layout(); save(fig, "matched-comparison", th)


def fig_ellipsoid(th, azim=-52, elev=24, fid="lyapunov-ellipsoid", legend=True, size=(7.6, 6.4)):
    c = style(th); M = J("site/data/model.json"); P = np.array(M["lqr"]["P"]); Kk = np.array(M["lqr"]["K"])
    pl = M["plant"]; A = np.array([[0, 1, 0], [0, -pl["F_L"] / pl["m"], 0], [1, 0, 0]]); B = np.array([[0], [-pl["G_L"] / pl["m"]], [0]])
    Acl = A - B @ Kk.reshape(1, 3)
    x0 = np.array([4.0, 2.0, 6.0]); c0 = float(x0 @ P @ x0)
    lam, V = np.linalg.eigh(P)
    fig = plt.figure(figsize=size); ax = fig.add_subplot(111, projection="3d"); ax.set_facecolor(c["bg"]); ax.computed_zorder = False
    u, v = np.meshgrid(np.linspace(0, 2 * np.pi, 56), np.linspace(0, np.pi, 28))
    S = np.stack([np.cos(u) * np.sin(v), np.sin(u) * np.sin(v), np.cos(v)])
    for frac, alpha in ((1.0, 0.16), (0.45, 0.10), (0.15, 0.10)):
        r = np.sqrt(c0 * frac / lam)[:, None, None]
        X = np.einsum("ij,jkl->ikl", V, r * S)
        ax.plot_surface(X[0], X[1], X[2], color=c["s1"], alpha=alpha, linewidth=0, antialiased=True, shade=True, zorder=1)
        ax.plot_wireframe(X[0], X[1], X[2], color=c["s1"], alpha=0.25 if frac == 1 else 0.18, linewidth=0.35, rstride=4, cstride=4, zorder=2)
    # principal axes
    for i, (lbl) in enumerate(["λ1", "λ2", "λ3"]):
        r = np.sqrt(c0 / lam[i]); d = V[:, i] * r
        ax.plot([-d[0], d[0]], [-d[1], d[1]], [-d[2], d[2]], color=c["ink2"], lw=1.1, alpha=.9, zorder=3)
    # trajectory
    ts = np.linspace(0, 30, 1500); dt = ts[1] - ts[0]; Ed = np.linalg.matrix_power(np.eye(3) + Acl * dt, 1)
    xs = [x0]
    for _ in ts[1:]: xs.append(Ed @ xs[-1])
    xs = np.array(xs); ax.plot(xs[:, 0], xs[:, 1], xs[:, 2], color=c["s2"], lw=2.8, zorder=10)
    ax.scatter(*x0, color=c["s2"], s=50, edgecolor=c["bg"], zorder=11); ax.scatter(0, 0, 0, color=c["ink"], s=30, marker="D")
    ax.set_xlabel("e [m]", labelpad=2); ax.set_ylabel("ė [m/s]", labelpad=2); ax.set_zlabel("η [m·s]", labelpad=2)
    for a in (ax.xaxis, ax.yaxis, ax.zaxis):
        a.pane.set_facecolor(c["bg"]); a.pane.set_edgecolor(c["grid"]); a._axinfo["grid"]["color"] = c["grid"]
    ax.view_init(elev=elev, azim=azim); ax.set_box_aspect((1, 1, 1))
    lim = max(np.sqrt(c0 / lam.min()), 1) * 0.8; ax.set_xlim(-lim, lim); ax.set_ylim(-lim, lim); ax.set_zlim(-lim, lim)
    if legend:
        ax.legend(handles=[Line2D([0], [0], color=c["s1"], lw=6, alpha=.4, label=f"level sets V = {c0:,.0f}, 45 %, 15 %"), Line2D([0], [0], color=c["s2"], lw=2.4, label="closed-loop trajectory from x₀ = (4, 2, 6)"), Line2D([0], [0], color=c["ink2"], lw=1.1, label="principal axes of P")], loc="upper left", fontsize=8.8, bbox_to_anchor=(0.0, 1.02))
    fig.suptitle("The energy bowl V = xᵀPx of the LQR design", x=0.02, ha="left", fontsize=12.5, fontweight="bold", y=0.97)
    save(fig, fid, th)


def fig_gof(th):
    c = style(th); col = colors(c); F = J("site/data/frequency.json"); w = np.array(F["omega"])
    fig, ax = plt.subplots(2, 2, figsize=(8.4, 6.2), sharex=True)
    for (key, lab, a) in (("abs_S", "|S|  sensitivity", ax[0, 0]), ("abs_T", "|T|  complementary", ax[0, 1]), ("abs_PS", "|PS|  load disturbance → output", ax[1, 0]), ("abs_CS", "|CS|  noise → control effort", ax[1, 1])):
        for k, ls in (("pid_obs", "-"), ("lqr_obs", "--"), ("pid_ideal_rate", ":")):
            if k in F["controllers"]:
                a.loglog(w, F["controllers"][k][key], color=col["pid_radar" if k == "pid_ideal_rate" else k], ls=ls, lw=1.9)
        a.set_title(lab); a.grid(True, which="both", alpha=.5)
        if key in ("abs_S", "abs_T"): a.axhline(1, color=c["ink2"], lw=0.9, ls=":")
    for a in ax[1]: a.set_xlabel("frequency ω [rad/s]")
    ax[0, 0].legend(handles=[Line2D([0], [0], color=col["pid_obs"], lw=2, label="PID, observer rate"), Line2D([0], [0], color=col["lqr_obs"], lw=2, ls="--", label="LQR + observer"), Line2D([0], [0], color=col["pid_radar"], lw=2, ls=":", label="PID, ideal derivative")], fontsize=8.8, loc="lower right")
    fig.suptitle("The Gang of Four (Level 2, nominal linear loops)", x=0.01, ha="left", fontsize=12.5, fontweight="bold"); fig.tight_layout(); save(fig, "gang-of-four", th)


def fig_poles_margins(th):
    c = style(th); col = colors(c); F = J("site/data/frequency.json"); M = J("results/margins.json")
    fig, ax = plt.subplots(1, 2, figsize=(8.6, 3.9))
    for k, mk in (("pid_obs", "o"), ("lqr_obs", "s"), ("pid_ideal_rate", "D")):
        p = np.array([complex(z["re"], z["im"]) for z in F["controllers"][k]["poles"]])
        ax[0].scatter(p.real, p.imag, marker=mk, s=46, color=col["pid_radar" if k == "pid_ideal_rate" else k], edgecolor=c["bg"], zorder=5)
    ax[0].axvline(0, color=c["ink2"], lw=1, ls=":"); ax[0].set_xscale("symlog", linthresh=0.3); ax[0].set_xlabel("real part [1/s]"); ax[0].set_ylabel("imaginary part [1/s]"); ax[0].set_title("Closed-loop poles")
    ks = ["pid_ideal_rate", "pid_obs", "lqr_obs"]; lab = ["PID\nideal rate", "PID\nobserver", "LQR\nobserver"]
    ax[1].bar(range(3), [M[k]["delay_margin_s"] for k in ks], color=[col["pid_radar"], col["pid_obs"], col["lqr_obs"]], width=0.55)
    for i, k in enumerate(ks): ax[1].text(i, M[k]["delay_margin_s"] + 0.012, f'{M[k]["delay_margin_s"]:.3f} s', ha="center", fontsize=9.5)
    ax[1].set_xticks(range(3)); ax[1].set_xticklabels(lab); ax[1].set_ylabel("delay margin [s]"); ax[1].set_title("Largest tolerated extra delay (nominal)"); ax[1].set_ylim(0, 0.75); ax[1].grid(axis="x", visible=False)
    fig.tight_layout(); save(fig, "poles-and-delay-margins", th)


def fig_observer(th):
    c = style(th); col = colors(c); O = J("site/data/observer.json"); V = J("results/p3c_verification.json")["observer_error"]
    fig, ax = plt.subplots(1, 2, figsize=(9.0, 3.9), gridspec_kw={"width_ratios": [1.5, 1]})
    t = np.array(O["t"]); err = np.array(O["series"]["lqr_obs"]["true_rate"]) - np.array(O["series"]["lqr_obs"]["estimate"])   # error = true - estimate
    ax[0].plot(t[: len(err)], err, color=col["lqr_obs"], lw=1.8); ax[0].axhline(0, color=c["ink2"], lw=1)
    ax[0].set_xlabel("time [s]"); ax[0].set_ylabel("rate error, true − estimate [m/s]"); ax[0].set_title("Observer error on the verified run (LQR + observer)")
    for wdw in O["windows"]:
        if wdw["controller"] == "lqr_obs": ax[0].axvspan(wdw["t0"], wdw["t1"], color=c["grid"], alpha=.5, lw=0)
    ws = [w for w in V["windows"] if w["controller"] == "lqr_obs"]
    names = ["cruise", "leader\nbraking", "standstill"]; labs = ["measured", "leader\nacceleration", "omitted\nleader speed", "nonlinearity,\ncommand"]
    meas = [w["max_abs_measured_error_mps"] for w in ws]
    ax[1].bar(range(len(ws)), meas, color=c["s2"], width=0.55)
    for i, vv in enumerate(meas): ax[1].text(i, vv + 0.06, f"{vv:.2f}", ha="center", fontsize=9.5)
    ax[1].set_xticks(range(len(ws))); ax[1].set_xticklabels([w["window"].split(",")[0].replace("after the leader has stopped", "standstill").replace("leader braking", "braking") for w in ws], fontsize=8.5)
    ax[1].set_ylabel("largest |error| [m/s]"); ax[1].set_title("By phase"); ax[1].grid(axis="x", visible=False)
    fig.tight_layout(); save(fig, "observer-error", th)


def fig_antiwindup(th):
    c = style(th); L = J("site/data/lesson_data.json")["anti_windup"]; a, b = L["runs"]["with_aw"], L["runs"]["without_aw"]
    fig, ax = plt.subplots(3, 1, figsize=(7.6, 6.4), sharex=True)
    ax[0].plot(b["t"], b["u_req"], color=c["s2"], lw=1.6, ls="--", label="request, without anti-windup"); ax[0].plot(a["t"], a["u_req"], color=c["s1"], lw=1.6, label="request, with anti-windup")
    ax[0].axhline(L["u_max"], color=c["ink2"], lw=1, ls=":"); ax[0].axhline(L["u_min"], color=c["ink2"], lw=1, ls=":"); ax[0].set_ylabel("u"); ax[0].legend(fontsize=8.8, ncol=2, loc="lower left")
    ax[1].plot(b["t"], b["eta"], color=c["s2"], ls="--", lw=1.8); ax[1].plot(a["t"], a["eta"], color=c["s1"], lw=1.8); ax[1].set_ylabel("integrator η [m·s]")
    ax[2].plot(b["t"], b["e"], color=c["s2"], ls="--", lw=1.8); ax[2].plot(a["t"], a["e"], color=c["s1"], lw=1.8); ax[2].axhline(0, color=c["ink2"], lw=1); ax[2].set_ylabel("e [m]"); ax[2].set_xlabel("time [s]")
    fig.suptitle("Saturation and anti-windup (Level 3, source-style over-speed profile)", x=0.01, ha="left", fontsize=12, fontweight="bold"); fig.tight_layout(); save(fig, "anti-windup", th)


def fig_sweep(th):
    c = style(th); R = J("site/data/lesson_data.json")["lqr_sweep"]["rows"]
    al = [r["alpha_scale"] for r in R]; fig, ax = plt.subplots(1, 3, figsize=(10, 3.5))
    ax[0].semilogx(al, [r["iae"] for r in R], "o-", color=c["s1"], lw=2); ax[0].set_ylabel("IAE [m·s]"); ax[0].set_title("Tracking cost")
    ax[1].semilogx(al, [min(abs(z[0]) for z in r["poles"] if abs(z[0]) < 1) for r in R], "s-", color=c["s2"], lw=2); ax[1].set_ylabel("slowest pole magnitude [1/s]"); ax[1].set_title("Slow poles barely move"); ax[1].set_ylim(0, 0.5)
    ax[2].semilogx(al, [r["peak_abs_u"] for r in R], "D-", color=c["s3"], lw=2); ax[2].axhline(1.2, color=c["ink2"], ls=":"); ax[2].set_ylabel("peak |u|"); ax[2].set_title("Peak effort hits the limit")
    for a in ax: a.set_xlabel("weight scale α")
    fig.tight_layout(); save(fig, "lqr-weight-sweep", th)


def fig_boundary(th):
    c = style(th); col = colors(c); D = J("site/data/robust_explorer.json")["boundary"]; sc = D["scan"]; g = sc["grid"]
    fig, ax = plt.subplots(figsize=(7.6, 3.9))
    for k, ls, mk in (("pid_obs", "-", "o"), ("lqr_obs", "--", "s")):
        y = np.array(sc["per_controller"][k]["min_bumper_gap_m"]); col_ = np.array(sc["per_controller"][k]["collision"])
        ax.plot(g, y, color=col[k], ls=ls, lw=1.8, marker=mk, ms=5)
        ax.scatter(np.array(g)[col_], y[col_], marker="x", s=70, color=c["bad"], zorder=6, linewidths=2)
    b = D["bisection"]["per_dt"][str(D["bisection"]["dts"][-1])]
    for k in ("pid_obs", "lqr_obs"): ax.axvline(b[k]["collides_up_to"], color=col[k], lw=1, ls=":")
    ax.axhline(0, color=c["bad"], lw=1.2, ls="--"); ax.set_xlabel("braking authority (× nominal brake gain)"); ax.set_ylabel("minimum bumper gap [m]")
    ax.legend(handles=[Line2D([0], [0], color=col["pid_obs"], marker="o", label="PID, gap only"), Line2D([0], [0], color=col["lqr_obs"], ls="--", marker="s", label="LQR + observer"), Line2D([0], [0], color=c["bad"], marker="x", ls="", ms=8, label="collision (run stops)")], fontsize=9, loc="upper left")
    ax.set_title("Local braking boundary: realistic stop, 15 m, nonlinear plant"); fig.tight_layout(); save(fig, "braking-boundary", th)


def fig_requirements(th):
    c = style(th); col = colors(c); R = J("results/p3c_verification.json")["requirements"]["controllers"]
    names = {"pid_ideal_rate": "PID ideal", "pid_obs": "PID + observer", "lqr_obs": "LQR + observer"}
    fig, ax = plt.subplots(1, 2, figsize=(8.8, 3.6))
    ks = list(names); cs = [col["pid_radar"], col["pid_obs"], col["lqr_obs"]]
    ax[0].bar(range(3), [R[k]["slowest_pole_time_constant_s"] for k in ks], color=cs, width=.55); ax[0].axhspan(4.66 * 0.9, 4.66 * 1.1, color=c["good"], alpha=.18, lw=0)
    ax[0].set_xticks(range(3)); ax[0].set_xticklabels([names[k] for k in ks], fontsize=8.8); ax[0].set_ylabel("slowest-pole time constant [s]"); ax[0].set_title("Slowest-pole time constant, band = source target ±10 % (assumed)"); ax[0].grid(axis="x", visible=False)
    ax[1].bar(range(3), [R[k]["a_plus_g_over_3"]["opposite_excursion_fraction"] * 100 for k in ks], color=cs, width=.55)
    ax[1].set_xticks(range(3)); ax[1].set_xticklabels([names[k] for k in ks], fontsize=8.8); ax[1].set_ylabel("opposite excursion [% of peak]"); ax[1].set_title("No-overshoot requirement"); ax[1].grid(axis="x", visible=False)
    fig.tight_layout(); save(fig, "requirements", th)


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [
        (fig_ellipsoid, "lyapunov-ellipsoid", "The Lyapunov energy bowl of the LQR design", "Nested level sets of V = xᵀPx in the (e, ė, η) space, with the closed-loop trajectory sliding to the origin.", "Every point on one ellipsoid has the same remaining optimal cost. The trajectory crosses each ellipsoid inward, which is V̇ < 0. The long axis is the direction in which the bowl is flattest (smallest eigenvalue of P).", "Level 2 (linear, unsaturated)", ["site/data/model.json (P, K, plant)"], 6, "labs/lqr.html"),
        (fig_comparison, "matched-comparison", "Matched controller comparison, realistic stop", "Speed, bumper gap and distance error of the three controllers on the same plant, limits and leader.", "The leader brakes to a stop from 30 m/s. Lower curves of |e| and a higher minimum gap are better. The measured-rate PID is a reference that isolates the cost of estimating the rate.", "Level 3 (nonlinear)", ["site/data/runs/nonlinear__realistic_stop__gap15.json"], 9, "lab.html"),
        (fig_gof, "gang-of-four", "The Gang of Four", "Sensitivity, complementary sensitivity, load sensitivity and noise-to-effort gain of the three loops.", "S is the attenuation of output disturbances, T the tracking and the noise path to the output, PS a force disturbance, CS how much control effort noise causes. S + T = 1 at every frequency.", "Level 2 (nominal linear)", ["site/data/frequency.json"], 8, "labs/gof.html"),
        (fig_poles_margins, "poles-and-delay-margins", "Closed-loop poles and delay margins", "Pole map of the three loops and the largest extra delay each tolerates.", "Poles to the left of the dashed axis are stable (symmetric-log horizontal scale). The delay margin is the phase margin divided by the crossover frequency.", "Level 2 (nominal linear)", ["site/data/frequency.json", "site/data/margins.json"], 8, "labs/gof.html"),
        (fig_observer, "observer-error", "Observer error by phase of the run", "Estimation error of the rate on the verified run, and its largest value in each phase.", "Error is true minus estimate. It is small in cruise, larger while the leader brakes (unknown leader acceleration) and largest at standstill under the lowest command, where the model is wrong.", "Level 3 (nonlinear)", ["site/data/observer.json", "site/data/p3c_verification.json"], 7, "labs/observer.html"),
        (fig_antiwindup, "anti-windup", "Anti-windup on and off", "Controller request, integrator state and distance error with and without back-calculation.", "The dotted lines are the input limits. Without the correction the integrator grows further while the command is stuck at a limit and the recovery is slower.", "Level 3 (nonlinear)", ["site/data/lesson_data.json"], 4, None),
        (fig_sweep, "lqr-weight-sweep", "LQR weight sweep", "Tracking cost, slowest pole and peak effort as the weight on the error grows.", "The slowest pole stays near the plant's own damping while the cost falls and the effort saturates: weighting the error harder buys accuracy, not speed.", "Level 3 (nonlinear)", ["site/data/lesson_data.json"], 5, None),
        (fig_boundary, "braking-boundary", "Local braking boundary", "Minimum bumper gap against braking authority with collisions marked.", "Crosses are collisions, where the simulator stops. One transition per controller, found by bisection and identical at three step sizes. It is a local finding, not a general ranking.", "Level 3 (nonlinear)", ["site/data/robust_explorer.json"], 10, None),
        (fig_requirements, "requirements", "HW8 requirements assessment", "Slowest-pole time constant and opposite excursion for the three loops, shown against the report's two figures.", "The green band is the design target from the MATLAB source with an assumed ±10 % tolerance; it is a reference, not a pass mark. The LQR's complex slow poles produce a small excursion opposite in sign, the bump the report noted on leaving saturation.", "Level 2 (linear)", ["site/data/p3c_verification.json"], 3, "labs/pid.html"),
    ]
    for fn, fid, title, cap, how, level, src, lesson, lab in jobs:
        for th in THEMES: fn(th)
        register(fid, title, cap, how, level, src, lesson, lab)
        print("figure", fid)
    import shutil
    shutil.copyfile(ROOT / "results" / "p3c_verification.json", ROOT / "site" / "data" / "p3c_verification.json")   # downloadable data for the figures that read it
    (ROOT / "site" / "data" / "figures.json").write_text(json.dumps(FIGS, indent=1), encoding="utf8")
    # frames of the rotating ellipsoid are produced by scripts/p3e_readme.py


if __name__ == "__main__":
    build()
