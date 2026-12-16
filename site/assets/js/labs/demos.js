// Smaller demonstrations used inside the lessons. Each is labelled analytic (computed live) or precomputed (verified simulator).
import * as N from "../numeric.js";
import { getJSON, svgEl } from "../common.js";
import { el, fmt, slider, Live, readout, verdict, labShell, loadModel, chip } from "./ui.js";
import { loops } from "./gof.js";

// ---- Lesson 1: geometry of following
export async function mountGeometry(host) {
  const { controls, view } = labShell(host, { title: "Following distance", kind: "analytic" });
  const st = { v: 20, L: 15, a: 6, len: 4.5 };
  const sv = slider(controls, { label: "Speed of both cars", min: 2, max: 40, step: 1, value: st.v, digits: 0, unit: "m/s", onInput: x => { st.v = x; draw(); } });
  const sl = slider(controls, { label: "Desired spacing L (front bumper to front bumper)", min: 6, max: 60, step: 1, value: st.L, digits: 0, unit: "m", onInput: x => { st.L = x; draw(); } });
  const sa = slider(controls, { label: "Hard braking of the leader", min: 3, max: 9, step: 0.5, value: st.a, digits: 1, unit: "m/s²", onInput: x => { st.a = x; draw(); } });
  const R = readout(controls, [["gap", "bumper gap = L − 4.5 m (assumed length)"], ["head", "time headway = bumper gap / speed"], ["stop", "braking distance v²/(2a)"], ["react", "time to cover the gap at the closing speed after the leader stops"]]);
  const svg = svgEl("svg", { viewBox: "0 0 600 120", role: "img", class: "diagram", "aria-label": "Two schematic cars on a road with the spacing and the bumper gap marked." }); view.append(svg, el("p", { class: "note", text: "Schematic: the horizontal scale is metres (600 px = 70 m); the cars' shape is not to scale." }));
  function draw() {
    const k = 600 / 70, x0 = 20, gap = st.L - st.len, xl = x0 + (st.len + gap) * k;
    svg.replaceChildren();
    const rect = (x, w, c, t) => { svg.append(svgEl("rect", { x, y: 50, width: w, height: 28, rx: 5, fill: c, stroke: "var(--ink-2)" })); const q = svgEl("text", { x: x + w / 2, y: 69, "text-anchor": "middle", fill: "#fff", "font-size": 12 }); q.textContent = t; svg.append(q); };
    svg.append(svgEl("rect", { x: 0, y: 82, width: 600, height: 6, fill: "var(--road)" }));
    rect(x0, st.len * k, "var(--s1)", "follower"); rect(xl, st.len * k, "var(--leader)", "leader");
    const arrow = (xa, xb, y, txt) => { svg.append(svgEl("path", { d: `M${xa} ${y} H${xb}`, stroke: "var(--ink)", "stroke-width": 1.5 })); const q = svgEl("text", { x: (xa + xb) / 2, y: y - 5, "text-anchor": "middle", fill: "var(--ink)", "font-size": 12 }); q.textContent = txt; svg.append(q); };
    arrow(x0 + st.len * k, xl, 42, `bumper gap ${fmt(gap, 1)} m`);
    const q = svgEl("text", { x: 300, y: 22, "text-anchor": "middle", fill: "var(--ink)", "font-size": 13 }); q.textContent = `spacing L = ${st.L} m (front bumper to front bumper)`; svg.append(q);
    R.gap.textContent = `${fmt(gap, 1)} m`; R.head.textContent = `${fmt(gap / st.v, 2)} s`; R.stop.textContent = `${fmt(st.v * st.v / (2 * st.a), 1)} m`;
    R.react.textContent = `the follower must brake as hard: stopping distances are equal, so the bumper gap ${fmt(gap, 1)} m is the whole margin`;
  }
  draw();
}

// ---- Lesson 2: nonlinear force and its tangent
export async function mountForce(host, { base = "" } = {}) {
  const M = await loadModel(base), V = M.vehicle, m = M.plant.m, g = M.plant.g;
  const { controls, view } = labShell(host, { title: "Linearisation explorer", kind: "analytic" });
  const st = { v0: 20, v: 30 };
  const s0 = slider(controls, { label: "Linearise at v₀", min: 5, max: 35, step: 0.5, value: st.v0, digits: 1, unit: "m/s", onInput: x => { st.v0 = x; draw(); } });
  const s1 = slider(controls, { label: "Evaluate at v", min: 5, max: 40, step: 0.5, value: st.v, digits: 1, unit: "m/s", onInput: x => { st.v = x; draw(); } });
  const R = readout(controls, [["lin", "u_ref, F_L, G_L at v₀"], ["err", "force error of the linear model at v"], ["rel", "relative to the net force scale F_L·|v − v₀|"]]);
  const ch = new Live(view, { title: "Net force at constant command u_ref: nonlinear model and its tangent line", xlabel: "speed v [m/s]", ylabel: "net force [N]", series: [{ name: "x", color: "var(--s1)", x: [0, 1], y: [0, 1] }], height: 260, xfmt: v => fmt(v, 0), summary: "Net force against speed." });
  function draw() {
    const l = N.linearise(st.v0, V, m, g), vs = Array.from({ length: 71 }, (_, i) => 3 + i * 0.5);
    const Fnl = v => N.netForce(v, l.u_ref, V, m, g, l.G_L), Flin = v => -l.F_L * (v - st.v0);
    R.lin.textContent = `${fmt(l.u_ref, 4)},  ${fmt(l.F_L, 2)} N·s/m,  ${fmt(l.G_L, 1)} N`;
    const err = Fnl(st.v) - Flin(st.v); R.err.textContent = `${fmt(err, 1)} N`; R.rel.textContent = Math.abs(st.v - st.v0) < 1e-9 ? "0 (same point)" : `${fmt(100 * err / (l.F_L * Math.abs(st.v - st.v0)), 1)} %`;
    ch.set({ series: [{ name: "nonlinear net force", color: "var(--s1)", x: vs, y: vs.map(Fnl) }, { name: "linear model −F_L (v − v₀)", color: "var(--s2)", dash: "7 4", x: vs, y: vs.map(Flin) }], vlines: [{ x: st.v0, label: "v₀" }, { x: st.v, label: "v" }], hlines: [{ y: 0, label: "zero net force" }] });
  }
  draw();
}

// ---- Lesson 4: anti-windup (precomputed)
export async function mountAW(host, { base = "" } = {}) {
  const D = (await getJSON(base + "data/lesson_data.json")).anti_windup;
  const { controls, view } = labShell(host, { title: "Anti-windup", kind: "precomputed" });
  const st = { aw: true };
  const cb = el("input", { type: "checkbox", id: "aw-on" }); cb.checked = true; cb.addEventListener("change", () => { st.aw = cb.checked; draw(); });
  controls.append(el("label", { for: "aw-on" }, cb, " Back-calculation anti-windup on"));
  const R = readout(controls, [["iae", "IAE [m·s]"], ["lim", "time at the input limit [s]"], ["eta", "largest |integrator state η|"]]);
  controls.append(el("p", { class: "note", text: `Verified simulator: nonlinear plant, ${D.scenario} profile, PID with observer, limits [${fmt(D.u_min, 1)}, ${fmt(D.u_max, 3)}]. Both runs are always drawn; the switch highlights one.` }));
  const cu = new Live(view, { title: "Controller request and applied command", xlabel: "time [s]", ylabel: "u", series: [{ name: "x", color: "var(--s1)", x: [0, 1], y: [0, 1] }], height: 230, xfmt: v => fmt(v, 0), summary: "Request and applied command." });
  const ce = new Live(view, { title: "Integrator state η (the 'stored energy')", xlabel: "time [s]", ylabel: "η [m·s]", series: [{ name: "x", color: "var(--s1)", x: [0, 1], y: [0, 1] }], height: 200, xfmt: v => fmt(v, 0), summary: "Integrator state." });
  const cd = new Live(view, { title: "Distance error e", xlabel: "time [s]", ylabel: "e [m]", series: [{ name: "x", color: "var(--s1)", x: [0, 1], y: [0, 1] }], height: 200, xfmt: v => fmt(v, 0), summary: "Distance error." });
  function draw() {
    const a = D.runs.with_aw, b = D.runs.without_aw, hl = st.aw ? a : b;
    R.iae.textContent = fmt(hl.iae, 1); R.lim.textContent = fmt(hl.time_at_limit_s, 2); R.eta.textContent = fmt(Math.max(...hl.eta.map(Math.abs)), 1);
    cu.set({ series: [{ name: "request (before the limit)", color: "var(--ink-2)", dash: "3 3", x: hl.t, y: hl.u_req }, { name: "applied", color: "var(--s1)", x: hl.t, y: hl.u }], hlines: [{ y: D.u_max, label: "upper limit" }, { y: D.u_min, label: "lower limit" }] });
    ce.set({ series: [{ name: "with anti-windup", color: "var(--s1)", width: st.aw ? 3 : 1.5, x: a.t, y: a.eta }, { name: "without", color: "var(--s2)", dash: "7 4", x: b.t, y: b.eta }] });
    cd.set({ series: [{ name: "with anti-windup", color: "var(--s1)", x: a.t, y: a.e }, { name: "without", color: "var(--s2)", dash: "7 4", x: b.t, y: b.e }], hlines: [{ y: 0, label: "e = 0" }] });
  }
  draw();
}

// ---- Lesson 5: LQR weight sweep (precomputed)
export async function mountSweep(host, { base = "" } = {}) {
  const D = (await getJSON(base + "data/lesson_data.json")).lqr_sweep;
  const { controls, view } = labShell(host, { title: "LQR weight sweep", kind: "precomputed" });
  const st = { i: 4 };
  const sl = slider(controls, { label: "Weight scale α (index in the sweep)", min: 0, max: D.rows.length - 1, step: 1, value: st.i, digits: 0, onInput: x => { st.i = x; draw(); } });
  const R = readout(controls, [["a", "α"], ["K", "K"], ["poles", "closed-loop poles"], ["iae", "IAE [m·s]"], ["pe", "peak |e| [m]"], ["pu", "RMS control effort"], ["gap", "min bumper gap [m]"]]);
  controls.append(el("p", { class: "note", text: `Verified simulator: nonlinear plant, realistic stop, ${D.gap_m} m spacing, R = ${D.R}. Q = α·diag(${D.Q_ratio.map(v => fmt(v, 4)).join(", ")}).` }));
  const ch = new Live(view, { title: "Cost of tracking against the weight on the error", xlabel: "α", ylabel: "IAE [m·s]", logx: true, series: [{ name: "x", color: "var(--s1)", x: [1, 2], y: [1, 2] }], height: 240, xfmt: v => fmt(v, 0), summary: "IAE against weight scale." });
  function draw() {
    const r = D.rows[Math.round(st.i)];
    R.a.textContent = r.alpha_scale; R.K.textContent = `[${r.K.map(v => fmt(v, 3)).join(", ")}]`;
    R.poles.textContent = r.poles.map(z => z[1] === 0 ? fmt(z[0], 3) : `${fmt(z[0], 3)} ± ${fmt(Math.abs(z[1]), 3)}j`).filter((v, i, a) => a.indexOf(v) === i).join(",  ");
    R.iae.textContent = fmt(r.iae, 1); R.pe.textContent = fmt(r.peak_abs_e, 2); R.pu.textContent = fmt(r.rms_u, 3); R.gap.textContent = fmt(r.min_bumper_gap_m, 2);
    ch.set({ series: [{ name: "IAE of the verified run", color: "var(--s1)", marker: "circle", x: D.rows.map(q => q.alpha_scale), y: D.rows.map(q => q.iae) }, { name: "selected", color: "var(--s2)", marker: "square", lines: false, r: 7, x: [r.alpha_scale], y: [r.iae] }] });
  }
  draw();
}

// ---- Lesson 9: fair comparison table (precomputed)
const FAIR = [["termination_reason", "termination", v => v], ["duration_s", "duration [s]", v => fmt(v, 2)], ["iae_m_s", "IAE [m·s] (compare only for equal duration)", v => fmt(v, 1)], ["rms_e_m", "RMS e [m]", v => fmt(v, 3)],
  ["peak_pos_e_m", "peak +e [m]", v => fmt(v, 2)], ["peak_neg_e_m", "peak −e [m]", v => fmt(v, 2)], ["min_bumper_gap_m", "min bumper gap [m]", v => fmt(v, 2)], ["standstill_error_m", "standstill error [m]", v => fmt(v, 2)],
  ["overshoot_brake_phase_m", "overshoot after the braking starts [m]", v => fmt(v, 2)], ["settling_time_brake_phase_s", "settling time (±0.5 m) [s]", v => fmt(v, 1)], ["peak_decel_mps2", "peak deceleration [m/s²]", v => fmt(v, 2)],
  ["peak_accel_mps2", "peak acceleration [m/s²]", v => fmt(v, 2)], ["time_at_saturation_moving_s", "time at input limit, moving [s]", v => fmt(v, 2)], ["time_at_saturation_standing_s", "time at input limit, standing still [s]", v => fmt(v, 2)],
  ["min_ttc_s", "min time-to-collision [s] (closing only)", v => fmt(v, 2)], ["min_headway_s", "min time headway [s] (moving)", v => fmt(v, 2)]];
export async function mountFair(host, { base = "" } = {}) {
  const { controls, view } = labShell(host, { title: "Fair comparison", kind: "precomputed" });
  const sel = (id, label, opts) => { const s = el("select", { id }); opts.forEach(([v, t]) => s.append(el("option", { value: v, text: t }))); controls.append(el("div", { class: "sl" }, el("label", { for: id, text: label }), s)); return s; };
  const sp = sel("fair-plant", "Model", [["nonlinear", "Level 3: nonlinear"], ["linear_full", "Level 2: corrected linear"]]);
  const ss = sel("fair-scn", "Scenario", [["realistic_stop", "realistic stop"], ["realistic_rolling", "realistic rolling"], ["src_standard", "source standard (37 s)"]]);
  const sg = sel("fair-gap", "Desired spacing", [["gap15", "15 m"], ["gap100", "100 m"]]);
  const tbl = el("table", { class: "mtable" }), note = el("p", { class: "note", role: "status" });
  view.append(el("div", { class: "table-scroll", role: "region", tabindex: "0", "aria-label": "Fair-comparison metrics" }, tbl), note);
  async function draw() {
    const d = await getJSON(`${base}data/runs/${sp.value}__${ss.value}__${sg.value}.json`), cs = ["pid_obs", "lqr_obs"];
    tbl.replaceChildren(el("caption", { text: `${d.scenario_label ?? ss.value}: matched PID and LQR, same plant, limits, observer and step` }), el("thead", {}, el("tr", {}, el("th", { scope: "col", text: "Metric" }), el("th", { scope: "col", text: "PID (gap only)" }), el("th", { scope: "col", text: "LQR + observer" }))));
    const tb = el("tbody"); tbl.append(tb);
    for (const [k, name, f] of FAIR) tb.append(el("tr", {}, el("th", { scope: "row", text: name, style: "text-align:left;white-space:normal;font-weight:400" }), ...cs.map(c => { const v = d.controllers[c].metrics[k]; return el("td", { text: v === null || v === undefined || Number.isNaN(v) ? "undefined" : f(v) }); })));
    const lens = cs.map(c => d.controllers[c].metrics.duration_s);
    note.textContent = lens[0] === lens[1] ? "Both runs have the same duration, so the integrated errors are comparable." : `The runs have different durations (${lens.map(v => fmt(v, 2)).join(" s and ")} s): do not compare IAE directly; use RMS and the event metrics.`;
  }
  [sp, ss, sg].forEach(s => s.addEventListener("change", draw)); await draw();
}

// ---- Lesson 10: delay margin (analytic)
export async function mountDelay(host, { base = "" } = {}) {
  const M = await loadModel(base), p = { m: M.plant.m, F_L: M.plant.F_L, G_L: M.plant.G_L };
  const { controls, view } = labShell(host, { title: "Delay margin", kind: "analytic" });
  const st = { d: 0.3 }, ws = N.logspace(-3, 1.5, 3000);
  const sl = slider(controls, { label: "Extra loop delay", min: 0, max: 1, step: 0.01, value: st.d, digits: 2, unit: "s", onInput: x => { st.d = x; draw(); } });
  const lp = loops(p, M, { zeta: M.pid.zeta, wn: M.pid.wn, tau0: M.pid.tau0, alpha: M.lqr.alpha_scale, R: M.lqr.R, fast: -M.observer.poles[1], slow: -M.observer.poles[0] });
  const tbl = el("table", { class: "mtable" }); view.append(el("div", { class: "table-scroll", role: "region", tabindex: "0", "aria-label": "Delay margins" }, tbl),
    el("p", { class: "note", text: "Nominal, continuous-time linear loop with one gain crossover: the loop stays stable while the extra delay is below phase margin / crossover frequency. This is not a sampled-data or saturated result, and not a guarantee for the nonlinear car." }));
  const names = { pid_obs: "PID (gap only)", lqr_obs: "LQR + observer", pid_ideal_rate: "PID, ideal derivative" };
  function draw() {
    tbl.replaceChildren(el("caption", { text: "Delay margin and verdict at the chosen delay" }), el("thead", {}, el("tr", {}, ...["Loop", "phase margin [deg]", "crossover [rad/s]", "delay margin [s]", "verdict"].map(h => el("th", { scope: "col", text: h })))));
    const tb = el("tbody"); tbl.append(tb);
    for (const id of Object.keys(names)) {
      const cr = N.crossovers(w => N.cmul(N.plantFR(p, w), lp.C[id](w)), ws)[0], ok = st.d < cr.delay_margin_s;
      tb.append(el("tr", {}, el("th", { scope: "row", text: names[id], style: "text-align:left;white-space:normal;font-weight:400" }), el("td", { text: fmt(cr.phase_margin_deg, 1) }), el("td", { text: fmt(cr.w, 3) }), el("td", { text: fmt(cr.delay_margin_s, 3) }), el("td", { class: ok ? "ok" : "bad", text: ok ? "✔ stable in the nominal linear loop" : "✖ unstable: delay exceeds the margin" })));
    }
  }
  draw();
}
