import { $, el, getJSON, fmt, initTheme, initFooter, SERIES, K } from "./common.js";
import { XYChart } from "./chart.js";
initTheme(); initFooter();
const F = await getJSON("data/frequency.json");
const NAMES = { pid_obs: SERIES.pid_obs.name, lqr_obs: SERIES.lqr_obs.name, pid_ideal_rate: "PID (ideal derivative, reference only)" };
const STY = { pid_obs: { ...SERIES.pid_obs, marker: "circle" }, lqr_obs: { ...SERIES.lqr_obs, marker: "square" }, pid_ideal_rate: { ...SERIES.pid_radar, marker: "diamond" } };
const ids = ["pid_obs", "lqr_obs", "pid_ideal_rate"];
const ser = (key, extra = {}) => ids.map(i => ({ name: NAMES[i], color: STY[i].color, dash: STY[i].dash, x: F.omega, y: F.controllers[i][key], ...extra }));
const gof = $("#gof");
for (const [k, t] of [["abs_S", "|S(jω)| sensitivity"], ["abs_T", "|T(jω)| complementary sensitivity"], ["abs_PS", "|PS(jω)| load disturbance to output"], ["abs_CS", "|CS(jω)| noise to input"]])
  new XYChart(gof, { title: t, xlabel: "frequency [rad/s]", ylabel: t.split(" ")[0], series: ser(k), logx: true, logy: true, xfmt: v => fmt(v, 3), summary: `${t} for the three loops on log-log axes.` }).render();
const bode = $("#bode");
const vl = ids.map(i => ({ x: F.margins[i].w_gc, label: `gain crossover (${NAMES[i].split(" (")[0]}${i === "pid_ideal_rate" ? ", ideal" : ""})` })).slice(0, 0);
new XYChart(bode, { title: "Loop gain |L(jω)| [dB]", xlabel: "frequency [rad/s]", ylabel: "dB", series: ser("L_db"), logx: true, hlines: [{ y: 0, label: "0 dB" }], xfmt: v => fmt(v, 3), summary: "Loop gain in decibels against frequency." }).render();
new XYChart(bode, { title: "Loop phase ∠L(jω) [deg]", xlabel: "frequency [rad/s]", ylabel: "degrees", series: ser("L_phase_deg"), logx: true, hlines: [{ y: -180, label: "−180°" }], xfmt: v => fmt(v, 3), summary: "Loop phase in degrees against frequency." }).render();
// pole map
const SZ = { pid_obs: { r: 9, hollow: true }, lqr_obs: { r: 6.5 }, pid_ideal_rate: { r: 4 } };
const pole = ids.map(i => ({ name: NAMES[i], color: STY[i].color, marker: STY[i].marker, lines: false, ...SZ[i], x: F.controllers[i].poles.map(p => p.re), y: F.controllers[i].poles.map(p => p.im) }));
new XYChart($("#poles"), { title: "Closed-loop poles", xlabel: "real part [1/s]", ylabel: "imaginary part [1/s]", series: pole, vlines: [{ x: 0, label: "stability boundary" }], height: 260, summary: "Closed-loop poles of the three loops; all lie in the left half-plane.", note: "All poles lie left of the stability boundary. Markers overlap where loops share a pole: the large hollow circle (PID with observer) and the diamond (ideal PID) share the three design poles; the observers add poles at \u22122 and \u22126." }).render();
// margins table
const m = F.margins, t = $("#margins-table");
const rows = [["Peak sensitivity Ms", "Ms", 3], ["Peak complementary sensitivity Mt", "Mt", 3], ["Lower gain margin k_min (loop gain may fall to this factor)", "gain_margin", 4], ["Phase margin [deg]", "phase_margin_deg", 1], ["Gain crossover [rad/s]", "w_gc", 3], ["Delay margin [s]", "delay_margin_s", 3], ["Peak |CS| (noise to input)", "peak_abs_CS", 2], ["Peak |PS|", "peak_abs_PS", 2], ["Slowest closed-loop pole (real part) [1/s]", "max_real_closed_loop_pole", 4]];
t.append(el("caption", { text: `Margins of the correct-sign loops, linear model at ${K.v_lin_mps} m/s (generated)` }), el("thead", {}, el("tr", {}, el("th", { scope: "col", text: "Quantity" }), ...ids.map(i => el("th", { scope: "col", text: NAMES[i] })))));
const tb = el("tbody");
for (const [n, k, d] of rows) tb.append(el("tr", {}, el("th", { scope: "row", text: n, style: "font-weight:400;text-align:left;white-space:normal" }), ...ids.map(i => el("td", { text: fmt(m[i][k], d) }))));
t.append(tb);
const fp = x => x.map(p => p.im === 0 ? fmt(p.re, 4) : `${fmt(p.re, 4)} ± ${fmt(Math.abs(p.im), 4)}j`).join(", ");
$("#ascoded").textContent = `As coded in the original scripts (wrong feedback sign): the PID loop has closed-loop poles ${fp(F.as_coded_poles.pid)}, one in the right half-plane; the LQR + observer loop has ${F.as_coded_poles.q2.filter(p => p.re > 1e-9).map(p => fmt(p.re, 4)).join(", ")} in the right half-plane and a pole at zero from a duplicated integrator. The Gang-of-Four plots in the original were therefore plots of an unstable loop (errata E4, E5).`;
$("#lqrpoles").textContent = F.lqr_design?.poles ? `LQR state-feedback poles (design): ${fp(F.lqr_design.poles)}. They are a complex pair, not "equal real poles" as the report text says (errata E9).` : "";
