"""Draw the P2 figures from results/*.csv only (no simulation here).  Run after scripts/p2_run.py."""
import csv
import pathlib
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
RES, FIG = ROOT / "results", ROOT / "results" / "figures"
FIG.mkdir(exist_ok=True)
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
# validated default palette, slots 1-3 (blue, orange, aqua); line style is the secondary encoding
STYLE = {"pid_obs": ("#257de0", "-", "PID (gap only, observer rate)"),
         "lqr_obs": ("#d9570f", "--", "LQR + observer (gap only)"),
         "pid_radar": ("#00977a", ":", "PID (radar rate, as in source)"),
         "pid_ideal_rate": ("#00977a", ":", "PID (ideal derivative)")}
plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                     "ytick.color": MUTED, "text.color": INK, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
                     "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": "white", "axes.facecolor": "white"})


def read(name):
    with open(RES / name, encoding="utf8") as fh:
        return list(csv.DictReader(fh))


def f(x):
    return float(x)


def timeseries(plant, scenario, gap):
    out = defaultdict(lambda: defaultdict(list))
    for r in read("matrix_timeseries.csv"):
        p, s, g, c = r["run_id"].split("|")
        if (p, s, g) == (plant, scenario, gap):
            for k in ("t", "e", "u", "vA", "vB", "bumper_gap"):
                out[c][k].append(f(r[k]))
    return out


def fig_timeseries(plant, scenario, gap, title, fname):
    d = timeseries(plant, scenario, gap)
    fig, ax = plt.subplots(4, 1, figsize=(7.2, 8.2), sharex=True)
    for c, (col, ls, lab) in ((c, STYLE[c]) for c in ("pid_obs", "lqr_obs", "pid_radar")):
        t = d[c]["t"]
        ax[0].plot(t, d[c]["e"], color=col, ls=ls, lw=2, label=lab)
        ax[1].plot(t, d[c]["u"], color=col, ls=ls, lw=2)
        ax[2].plot(t, d[c]["vB"], color=col, ls=ls, lw=2)
        ax[3].plot(t, d[c]["bumper_gap"], color=col, ls=ls, lw=2)
    ax[2].plot(d["pid_obs"]["t"], d["pid_obs"]["vA"], color=INK, lw=1.2, label="leader")
    ax[3].axhline(2.0, color=MUTED, lw=1, ls=(0, (1, 2))); ax[3].axhline(0.0, color=INK, lw=1)
    ax[0].set_ylabel("distance error e [m]"); ax[1].set_ylabel("command u (increment)")
    ax[2].set_ylabel("speed [m/s]"); ax[3].set_ylabel("bumper gap [m]"); ax[3].set_xlabel("time [s]")
    ax[0].legend(frameon=False, loc="best"); ax[2].legend(frameon=False, loc="best")
    fig.suptitle(title, fontsize=10, x=0.01, ha="left")
    fig.tight_layout(); fig.savefig(FIG / fname, dpi=150); plt.close(fig)


def fig_gof():
    rows = read("gof_frequency_response.csv")
    by = defaultdict(lambda: defaultdict(list))
    for r in rows:
        by[r["controller"]]["w"].append(f(r["omega_rad_s"]))
        for k in ("S", "T", "PS", "CS"):
            by[r["controller"]][k].append(f(r["abs_" + k]))
    fig, ax = plt.subplots(2, 2, figsize=(7.4, 6.0), sharex=True)
    for a, k in zip(ax.ravel(), ("S", "T", "PS", "CS")):
        for c in ("pid_obs", "lqr_obs", "pid_ideal_rate"):
            col, ls, lab = STYLE[c]
            a.loglog(by[c]["w"], by[c][k], color=col, ls=ls, lw=2, label=lab)
        a.set_title(f"|{k}(jw)|", loc="left", fontsize=9)
    for a in ax[1]:
        a.set_xlabel("frequency [rad/s]")
    ax[0, 0].legend(frameon=False, fontsize=8, loc="lower right")
    fig.suptitle("Gang of Four, correct feedback sign (linear model at 20 m/s)", fontsize=10, x=0.01, ha="left")
    fig.tight_layout(); fig.savefig(FIG / "fig_gang_of_four.png", dpi=150); plt.close(fig)


def fig_robust(scn, gap, metric, ylabel, fname, title):
    rows = [r for r in read("robustness_aggregate.csv") if r["scenario"] == scn and r["gap"] == gap]
    # sensor and actuator delay give bit-identical trajectories (tests/test_p2.py), so one "loop delay" panel
    cats = [("mass", "mass scale", 1.0), ("drag", "Cd scale", 1.0), ("noise", "gap noise sigma [m]", 0.0),
            ("actuator_delay", "loop delay: sensor or actuator [s]", 0.0), ("braking", "brake gain scale (1 = G_L)", 1.0)]
    nom = {r["controller"]: r for r in rows if r["category"] == "nominal"}
    fig, ax = plt.subplots(2, 3, figsize=(9.6, 5.6))
    for a, (cat, xl, x0) in zip(ax.ravel(), cats):
        for c in ("pid_obs", "lqr_obs"):
            col, ls, lab = STYLE[c]
            pts = [(x0, f(nom[c][metric]), int(nom[c]["collisions"]))]
            pts += [(f(r["value"]), f(r[metric]), int(r["collisions"])) for r in rows if r["category"] == cat and r["controller"] == c]
            pts.sort()
            a.plot([p[0] for p in pts], [p[1] for p in pts], color=col, ls=ls, lw=2, marker="o", ms=8, mec="white", mew=2, label=lab)
            hit = [p for p in pts if p[2] > 0]
            if hit:
                a.plot([p[0] for p in hit], [p[1] for p in hit], ls="none", marker="x", color=INK, ms=10, mew=2)
        a.set_xlabel(xl); a.set_ylabel(ylabel)
    leg = ax[1, 2]
    leg.axis("off")
    for c in ("pid_obs", "lqr_obs"):
        col, ls, lab = STYLE[c]
        leg.plot([], [], color=col, ls=ls, lw=2, marker="o", ms=8, label=lab)
    leg.plot([], [], ls="none", marker="x", color=INK, ms=10, mew=2, label="collision in at least one run")
    leg.legend(frameon=False, loc="center left")
    fig.suptitle(title, fontsize=10, x=0.01, ha="left")
    fig.tight_layout(); fig.savefig(FIG / fname, dpi=150); plt.close(fig)


if __name__ == "__main__":
    fig_gof()
    fig_timeseries("nonlinear", "realistic_stop", "gap100", "Nonlinear plant, realistic stop, headline gap 100 m (assumed profile)", "fig_realistic_stop_gap100.png")
    fig_timeseries("nonlinear", "realistic_stop", "gap15", "Nonlinear plant, realistic stop, gap 15 m (assumed profile)", "fig_realistic_stop_gap15.png")
    fig_timeseries("nonlinear", "realistic_rolling", "gap100", "Nonlinear plant, realistic rolling traffic, gap 100 m (assumed profile)", "fig_realistic_rolling_gap100.png")
    fig_timeseries("nonlinear", "q2_stop", "gap100", "Source-style stop profile (leader peaks at 81.75 m/s: NOT realistic), nonlinear plant, gap 100 m", "fig_source_stop_unrealistic.png")
    fig_robust("realistic_stop", "gap15", "worst_min_bumper_gap_m", "worst min bumper gap [m]", "fig_robustness_min_gap_gap15.png",
               "Robustness, realistic stop, gap 15 m: worst minimum bumper gap (nonlinear plant)")
    fig_robust("realistic_rolling", "gap100", "worst_max_abs_e_m", "worst max |e| [m]", "fig_robustness_tracking_gap100.png",
               "Robustness, realistic rolling traffic, gap 100 m: worst peak distance error (nonlinear plant)")
    print("figures written to", FIG)
