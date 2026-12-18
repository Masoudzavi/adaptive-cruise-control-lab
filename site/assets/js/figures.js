import { getJSON, fmt, SERIES, K } from "./common.js";
import { XYChart } from "./chart.js";
/** Static figures built from generated data (shared by the older lesson figures). */
export async function mountFigure(host, kind) {
  const BASE = host.closest("[data-base]")?.dataset.base ?? "";

    if (kind === "lqr_poles" || kind === "bode") {
    const F = await getJSON("" + BASE + "data/frequency.json");
    if (kind === "lqr_poles") {
      const p = F.controllers.lqr_obs.poles;
      new XYChart(host, { title: "Closed-loop poles of the LQR + observer loop", xlabel: "real part [1/s]", ylabel: "imaginary part [1/s]", series: [{ name: "poles", color: SERIES.lqr_obs.color, marker: "square", lines: false, x: p.map(q => q.re), y: p.map(q => q.im) }], vlines: [{ x: 0, label: "stability boundary" }], summary: "Poles of the LQR with observer loop." }).render();
    } else {
      const ids = ["pid_obs", "lqr_obs"];
      new XYChart(host, { title: "Loop gain |L(jω)| in dB", xlabel: "frequency [rad/s]", ylabel: "dB", logx: true, hlines: [{ y: 0, label: "0 dB" }], xfmt: v => fmt(v, 3),
        series: ids.map(i => ({ name: SERIES[i].name, color: SERIES[i].color, dash: SERIES[i].dash, x: F.omega, y: F.controllers[i].L_db })), summary: "Loop gain in decibels against frequency." }).render();
    }
  } else if (kind === "braking") {
    const rows = await getJSON("" + BASE + "data/robustness.json");
    const ser = ["pid_obs", "lqr_obs"].map((c, k) => {
      const pts = [{ x: 1, y: rows.find(r => r.category === "nominal" && r.scenario === "realistic_stop" && r.gap === "gap15" && r.controller === c).worst_min_bumper_gap_m, f: false },
        ...rows.filter(r => r.category === "braking" && r.scenario === "realistic_stop" && r.gap === "gap15" && r.controller === c).map(r => ({ x: r.value, y: r.worst_min_bumper_gap_m, f: r.collisions > 0 }))].sort((a, b) => a.x - b.x);
      return { name: SERIES[c].name, color: SERIES[c].color, dash: SERIES[c].dash, marker: k ? "square" : "circle", x: pts.map(p => p.x), y: pts.map(p => p.y), flags: pts.map(p => p.f) };
    });
    new XYChart(host, { title: `Minimum bumper gap against braking authority (realistic stop, ${K.gap_short_m} m spacing)`, xlabel: "brake gain scale (1 = default)", ylabel: "min bumper gap [m]", series: ser, hlines: [{ y: 0, label: "0 m: collision" }], summary: "Minimum bumper gap against the brake gain scale; crosses mark collisions." }).render();
  } else if (kind === "observer") {
    const O = await getJSON("" + BASE + "data/observer.json"), c = "lqr_obs", S = O.series[c];
    const after = O.windows.find(w => w.controller === c && w.name.startsWith("after"));
    new XYChart(host, { title: `Observer estimate against true spacing rate (LQR + observer, realistic stop, ${K.gap_short_m} m, nonlinear model)`, xlabel: "time [s]", ylabel: "spacing rate [m/s]", xfmt: v => fmt(v, 0),
      hlines: [{ y: 0, label: "0: true rate at rest" }], vlines: [{ x: after.t0, label: `window after the stop starts (${after.t0} s)` }],
      series: [{ name: "true rate", color: SERIES.leader.color, dash: SERIES.leader.dash, x: O.t, y: S.true_rate }, { name: "observer estimate", color: SERIES.lqr_obs.color, dash: SERIES.lqr_obs.dash, x: O.t, y: S.estimate }],
      note: `After the cars stop the true rate is 0 and the estimate reaches ${fmt(after.max_abs_error_mps, 1)} m/s.`, summary: "True spacing rate and the observer's estimate against time; the estimate drifts away from zero after standstill." }).render();
  } else if (kind === "replay") {
    const R = await getJSON("" + BASE + "data/replay.json");
    new XYChart(host, { title: "Leader and follower speed, PID standard profile as written", xlabel: "time [s]", ylabel: "speed [m/s]", xfmt: v => fmt(v, 0), hlines: [{ y: 0, label: "zero speed" }],
      series: [{ name: "Leader", color: SERIES.leader.color, dash: SERIES.leader.dash, x: R.t, y: R.as_written.vA }, { name: "Follower", color: SERIES.pid_obs.color, x: R.t, y: R.as_written.vB }], summary: "Leader and follower speed in the historical replay." }).render();
  }
}
