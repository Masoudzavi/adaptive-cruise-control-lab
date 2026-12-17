// Smaller demonstrations used inside the lessons. Each is labelled analytic (computed live) or precomputed (verified simulator).
import * as N from "../numeric.js";
import { getJSON, svgEl, vehicleLength, K } from "../common.js";
import { el, fmt, slider, Live, readout, verdict, labShell, loadModel, chip } from "./ui.js";
import { loops } from "./gof.js";

// ---- Lesson 1: geometry of following
export async function mountGeometry(host) {
  const { controls, view } = labShell(host, { title: "Following distance", kind: "analytic" });
  const st = { v: 20, L: 15, a: 6, len: vehicleLength() };
  const sv = slider(controls, { label: "Speed of both cars", min: 2, max: 40, step: 1, value: st.v, digits: 0, unit: "m/s", onInput: x => { st.v = x; draw(); } });
  const sl = slider(controls, { label: "Desired spacing L (front bumper to front bumper)", min: 6, max: 60, step: 1, value: st.L, digits: 0, unit: "m", onInput: x => { st.L = x; draw(); } });
  const sa = slider(controls, { label: "Hard braking of the leader", min: 3, max: 9, step: 0.5, value: st.a, digits: 1, unit: "m/s²", onInput: x => { st.a = x; draw(); } });
  const R = readout(controls, [["gap", `bumper gap = L − ${st.len} m (assumed length)`], ["head", "time headway = bumper gap / speed"], ["stop", "braking distance v²/(2a)"], ["react", "time to cover the gap at the closing speed after the leader stops"]]);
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
  ["overshoot_brake_phase_m", "overshoot after the braking starts [m]", v => fmt(v, 2)], ["settling_time_brake_phase_s", `settling time (±${K.settling_band_m} m) [s]`, v => fmt(v, 1)], ["peak_decel_mps2", "peak deceleration [m/s²]", v => fmt(v, 2)],
  ["peak_accel_mps2", "peak acceleration [m/s²]", v => fmt(v, 2)], ["time_at_saturation_moving_s", "time at input limit, moving [s]", v => fmt(v, 2)], ["time_at_saturation_standing_s", "time at input limit, standing still [s]", v => fmt(v, 2)],
  ["min_ttc_s", "min time-to-collision [s] (closing only)", v => fmt(v, 2)], ["min_headway_s", "min time headway [s] (moving)", v => fmt(v, 2)]];
export async function mountFair(host, { base = "" } = {}) {
  const { controls, view } = labShell(host, { title: "Fair comparison", kind: "precomputed" });
  const sel = (id, label, opts) => { const s = el("select", { id }); opts.forEach(([v, t]) => s.append(el("option", { value: v, text: t }))); controls.append(el("div", { class: "sl" }, el("label", { for: id, text: label }), s)); return s; };
  const sp = sel("fair-plant", "Model", [["nonlinear", "Level 3: nonlinear"], ["linear_full", "Level 2: corrected linear"]]);
  const ss = sel("fair-scn", "Scenario", [["realistic_stop", "realistic stop"], ["realistic_rolling", "realistic rolling"], ["src_standard", `source standard (${K.source_standard_end_s} s)`]]);
  const sg = sel("fair-gap", "Desired spacing", [["gap15", `${K.gap_short_m} m`], ["gap100", `${K.gap_long_m} m`]]);
  const tbl = el("table", { class: "mtable" }), note = el("p", { class: "note", role: "status" });
  view.append(el("div", { class: "table-scroll", role: "region", tabindex: "0", "aria-label": "Fair-comparison metrics" }, tbl), note);
  async function draw() {
    const d = await getJSON(`${base}data/runs/${sp.value}__${ss.value}__${sg.value}.json`), cs = ["pid_obs", "lqr_obs"];
    tbl.replaceChildren(el("caption", { text: `${d.scenario_label ?? ss.value}: matched PID and LQR, same plant, limits, observer and step` }), el("thead", {}, el("tr", {}, el("th", { scope: "col", text: "Metric" }), el("th", { scope: "col", text: "PID (gap only)" }), el("th", { scope: "col", text: "LQR + observer" }))));
    const tb = el("tbody"); tbl.append(tb);
    for (const [k, name, f] of FAIR) tb.append(el("tr", {}, el("th", { scope: "row", text: name, style: "text-align:left;white-space:normal;font-weight:400" }), ...cs.map(c => { const v = d.controllers[c].metrics[k]; return el("td", { text: v === null || v === undefined || Number.isNaN(v) ? "not defined" : f(v) }); })));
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

// ---- Demo 11: matched controller comparison (precomputed, verified simulator)
const CMP = [["pid_obs", "PID, gap only (observer rate)", "var(--s1)"], ["lqr_obs", "LQR + observer (gap only)", "var(--s2)"], ["pid_radar", "PID, measured rate (radar)", "var(--s3)"]];
export async function mountCompare(host, { base = "" } = {}) {
  const { controls, view } = labShell(host, { title: "Matched controller comparison", kind: "precomputed" });
  const sel = (id, label, opts) => { const s = el("select", { id }); opts.forEach(([v, t]) => s.append(el("option", { value: v, text: t }))); controls.append(el("div", { class: "sl" }, el("label", { for: id, text: label }), s)); return s; };
  const sp = sel("cmp-scn", "Leader profile", [["realistic_stop", "realistic stop"], ["realistic_rolling", "realistic rolling traffic"]]);
  const sg = sel("cmp-gap", "Desired spacing", [["gap15", `${K.gap_short_m} m`], ["gap100", `${K.gap_long_m} m`]]);
  let D, T = 0, timer = null;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const tsl = slider(controls, { label: "Time cursor", min: 0, max: 70, step: "any", value: 0, digits: 1, unit: "s", onInput: x => { T = x; draw(); } });
  const play = el("button", { type: "button", class: "btn", text: reduce ? "Play (disabled: reduced motion is on)" : "▶ Play" }); play.disabled = reduce;
  const stop = () => { clearInterval(timer); timer = null; play.textContent = reduce ? "Play (disabled: reduced motion is on)" : "▶ Play"; };
  play.addEventListener("click", () => { if (timer) return stop(); if (T >= D.tmax - 0.05) T = 0; play.textContent = "❚❚ Pause"; timer = setInterval(() => { T = Math.min(D.tmax, T + K.run_dt_s); tsl.set(T); draw(); if (T >= D.tmax) stop(); }, 60); });
  controls.append(play);
  const R = readout(controls, [["pid_obs", "PID, gap only: gap · speed"], ["lqr_obs", "LQR + observer: gap · speed"], ["pid_radar", "PID, measured rate: gap · speed"]]);
  const svg = svgEl("svg", { viewBox: "0 0 640 250", role: "img", class: "diagram", "aria-label": "Three lanes, one per controller. In each lane the leader car sits ahead of the follower car at the true bumper gap; the scale is metres." });
  const note = el("p", { class: "note", role: "status" });
  const mk = (title, ylabel, h = 190) => new Live(view, { title, xlabel: "time [s]", ylabel, series: [{ name: "x", color: "var(--s1)", x: [0, 1], y: [0, 1] }], height: h, xfmt: v => fmt(v, 0), summary: title });
  view.prepend(svg, note);
  const cE = mk("Distance error e", "e [m]"), cV = mk("Follower speed", "v [m/s]"), cA = mk(`Follower acceleration (finite difference of the speed, ${K.run_dt_s} s grid)`, "a [m/s²]"), cU = mk("Actuator effort: applied command increment u (limits are the corrected ones)", "u");
  const expl = el("div", { class: "callout insight" }); view.append(expl);
  const dataTable = el("table", { class: "mtable" }); view.append(el("div", { class: "table-scroll", role: "region", tabindex: "0", "aria-label": "Comparison metrics" }, dataTable));
  const idx = (t, T) => { let i = 0; while (i < t.length - 1 && t[i + 1] <= T + 1e-9) i++; return i; };
  function drawScene() {
    svg.replaceChildren(); const k = 560 / 40;
    CMP.forEach(([id, name, col], n) => {
      const c = D.controllers[id], i = idx(c.t, T), y = 20 + n * 78, gap = c.bumper_gap[i], over = T > c.end.time_s + 1e-9;
      const dead = c.end.reason === "collision" && T >= c.end.time_s - 1e-9;
      svg.append(svgEl("rect", { x: 0, y: y + 38, width: 640, height: 4, fill: "var(--road)" }));
      const lab = svgEl("text", { x: 8, y: y + 8, fill: "var(--ink)", "font-size": 13 }); lab.textContent = name; svg.append(lab);
      const x0 = 40, car = (x, w, fill, t) => { svg.append(svgEl("rect", { x, y: y + 14, width: w, height: 22, rx: 5, fill, stroke: dead ? "var(--bad)" : "var(--ink-2)", "stroke-width": dead ? 2.5 : 1 })); const q = svgEl("text", { x: x + w / 2, y: y + 30, "text-anchor": "middle", fill: "#fff", "font-size": 11 }); q.textContent = t; svg.append(q); };
      const L = vehicleLength() * k; car(x0, L, col, "follower"); car(x0 + L + Math.max(gap, 0) * k, L, "var(--leader)", "leader");
      const g = svgEl("text", { x: x0 + L + Math.max(gap, 0) * k / 2, y: y + 56, "text-anchor": "middle", fill: dead ? "var(--bad)" : "var(--ink)", "font-size": 12 });
      g.textContent = dead ? `✕ collision at ${fmt(c.end.time_s, 2)} s` : `gap ${fmt(gap, 1)} m`; svg.append(g);
      R[id].textContent = `${fmt(gap, 2)} m · ${fmt(c.vB[i], 1)} m/s${over ? " (run ended)" : ""}`;
    });
  }
  function draw() { drawScene(); const vl = [{ x: T, label: "cursor" }]; for (const ch of [cE, cV, cA, cU]) ch.chart.vlines = vl; for (const ch of [cE, cV, cA, cU]) ch.chart.render(); }
  async function load() {
    stop(); D = await getJSON(`${base}data/runs/nonlinear__${sp.value}__${sg.value}.json`);
    D.tmax = Math.max(...CMP.map(([id]) => D.controllers[id].end.time_s)); T = 0; tsl.input.max = D.tmax; tsl.set(0);
    const mkS = f => CMP.map(([id, name, col, ], n) => { const c = D.controllers[id]; const [x, y] = f(c); return { name, color: col, dash: n === 2 ? "2 4" : n === 1 ? "7 4" : undefined, x, y }; });
    const vl = [{ x: 0, label: "cursor" }];
    cE.set({ series: mkS(c => [c.t, c.e]), vlines: vl, hlines: [{ y: 0, label: "e = 0" }] }); cV.set({ series: mkS(c => [c.t, c.vB]), vlines: vl, hlines: [] });
    cA.set({ series: mkS(c => [c.t.slice(1), c.vB.slice(1).map((v, i) => (v - c.vB[i]) / (c.t[i + 1] - c.t[i]))]), vlines: vl, hlines: [{ y: 0, label: "0" }] });
    cU.set({ series: mkS(c => [c.t, c.u]), vlines: vl, hlines: [] });
    const M = id => D.controllers[id].metrics, rms = id => M(id).rms_e_m, best = CMP.map(([id]) => id).sort((a, b) => rms(a) - rms(b))[0];
    dataTable.replaceChildren(el("caption", { text: `Same plant, limits and step. ${D.scenario_label ?? sp.value}, spacing ${sg.value === "gap15" ? 15 : 100} m` }), el("thead", {}, el("tr", {}, el("th", { scope: "col", text: "Metric" }), ...CMP.map(([, n]) => el("th", { scope: "col", text: n })))));
    const tb = el("tbody"); dataTable.append(tb);
    for (const [k, name, f] of [["rms_e_m", "RMS e [m]", v => fmt(v, 3)], ["peak_neg_e_m", "peak −e [m]", v => fmt(v, 2)], ["min_bumper_gap_m", "min bumper gap [m]", v => fmt(v, 2)], ["iae_m_s", "IAE [m·s]", v => fmt(v, 1)], ["peak_decel_mps2", "peak deceleration [m/s²]", v => fmt(v, 2)]])
      tb.append(el("tr", {}, el("th", { scope: "row", text: name, style: "text-align:left;white-space:normal;font-weight:400" }), ...CMP.map(([id]) => el("td", { text: M(id)[k] == null ? "not defined" : f(M(id)[k]) }))));
    expl.replaceChildren(el("strong", { text: "Why better information can beat a smarter controller" }),
      el("p", { text: `The third lane runs the same PID as the first, but it is given the measured gap rate instead of the observer's estimate. In this run it has the ${best === "pid_radar" ? "smallest" : "not the smallest"} RMS error of the three (${CMP.map(([id, n]) => `${n}: ${fmt(rms(id), 3)} m`).join("; ")}). The LQR is the more sophisticated design, but it is fed the same biased estimate as the first PID (lesson 7): the observer error enters every controller that uses it, and a better controller cannot correct for information it does not have.` }),
      el("p", { text: "Caution: the measured-rate PID is an informational reference, not a matched sensing configuration (the matched controllers see only the gap). In this scenario it shows what better state information is worth; it does not rank PID against LQR in general. See lesson 9 for the fair-comparison rules." }));
    draw();
  }
  [sp, sg].forEach(s => s.addEventListener("change", load)); await load();
}

// ---- Demo 12: robustness and failure explorer (precomputed, verified simulator)
export async function mountRobust(host, { base = "" } = {}) {
  const D = await getJSON(base + "data/robust_explorer.json");
  const { controls, view } = labShell(host, { title: "Robustness and failure explorer", kind: "precomputed" });
  const st = { i: 0 };
  const scales = D.brake_scales;
  const sl = slider(controls, { label: "Braking authority (fraction of the nominal brake gain)", min: 0, max: scales.length - 1, step: 1, value: scales.indexOf("0.60"), digits: 0, onInput: x => { st.i = Math.round(x); draw(); } });
  sl.input.setAttribute("aria-valuetext", scales[scales.indexOf("0.60")]);
  const lab = el("p", { class: "note", role: "status" }); controls.append(lab);
  const R = readout(controls, [["pid", "PID, gap only"], ["lqr", "LQR + observer"]]);
  const svg = svgEl("svg", { viewBox: "0 0 640 130", role: "img", class: "diagram", "aria-label": "Bumper gap at the end of the run for the two controllers at the chosen braking authority." });
  const mk = (title, ylabel, h = 220, xl = "time [s]") => new Live(view, { title, xlabel: xl, ylabel, series: [{ name: "x", color: "var(--s1)", x: [0, 1], y: [0, 1] }], height: h, xfmt: v => fmt(v, 0), summary: title });
  const cG = mk("Bumper gap: the ✕ marks the instant of collision, where the run stops", "bumper gap [m]"), cS = mk(`Local braking boundary: minimum bumper gap against braking authority (scan of ${D.boundary.scan.grid.length} values, ${fmt(D.boundary.scan.grid[0], 2)} to ${fmt(D.boundary.scan.grid[D.boundary.scan.grid.length - 1], 2)})`, "min gap [m]", 220, "braking authority (× nominal brake gain)");
  const expl = el("div", { class: "callout warn" }); view.append(expl);
  const tbl = el("table", { class: "mtable" }), tbl2 = el("table", { class: "mtable" });
  view.append(el("div", { class: "table-scroll", role: "region", tabindex: "0", "aria-label": "Noise and delay experiments" }, tbl), el("div", { class: "table-scroll", role: "region", tabindex: "0", "aria-label": "Boundary resolution" }, tbl2));
  const sc = D.boundary.scan, pc = sc.per_controller;
  cS.set({ series: [{ name: "PID, gap only", color: "var(--s1)", marker: "circle", x: sc.grid, y: pc.pid_obs.min_bumper_gap_m, flags: pc.pid_obs.collision }, { name: "LQR + observer", color: "var(--s2)", dash: "7 4", marker: "square", x: sc.grid, y: pc.lqr_obs.min_bumper_gap_m, flags: pc.lqr_obs.collision }], hlines: [{ y: 0, label: "bumper gap = 0 (collision)" }] });
  function draw() {
    const key = scales[st.i], run = D.runs[key]; lab.textContent = `Braking authority ${key} × nominal.`;
    sl.input.setAttribute("aria-valuetext", `${key} times nominal`); sl.input.parentElement.querySelector("output").textContent = `${key} ×`;
    const ser = [["pid_obs", "PID, gap only", "var(--s1)", undefined], ["lqr_obs", "LQR + observer", "var(--s2)", "7 4"]].map(([id, name, col, dash]) => { const r = run[id], n = r.t.length; return { name, color: col, dash, x: r.t, y: r.bumper_gap, marker: undefined, flags: r.t.map((_, i) => r.collision && i === n - 1) }; });
    cG.set({ series: ser, hlines: [{ y: 0, label: "bumper gap = 0" }] });
    R.pid.textContent = run.pid_obs.collision ? `✕ collision at ${fmt(run.pid_obs.end.time_s, 2)} s` : `no collision, min gap ${fmt(run.pid_obs.min_bumper_gap_m, 2)} m`;
    R.lqr.textContent = run.lqr_obs.collision ? `✕ collision at ${fmt(run.lqr_obs.end.time_s, 2)} s` : `no collision, min gap ${fmt(run.lqr_obs.min_bumper_gap_m, 2)} m`;
  }
  const b = D.boundary.bisection, fine = b.per_dt[String(b.dts[b.dts.length - 1])];
  expl.append(el("strong", { text: "What this does and does not show" }),
    el("p", { text: `Boundary (bisection, tolerance ${b.tolerance}): PID collides up to ${fmt(fine.pid_obs.collides_up_to, 4)} and not from ${fmt(fine.pid_obs.no_collision_from, 4)}; LQR collides up to ${fmt(fine.lqr_obs.collides_up_to, 4)} and not from ${fmt(fine.lqr_obs.no_collision_from, 4)}. The values are the same at ${b.dts.join(", ")} s steps, so they are not a numerical-step artefact.` }),
    el("p", { text: `Numerical uncertainty: the last digit is not meaningful, the bracket is as wide as the tolerance. The ${D.boundary.scan.grid.length}-point scan shows exactly one transition per controller.` }),
    el("ul", {}, ...D.limits.map(t => el("li", { text: t }))));
  const rows = D.summary_rows.filter(r => r.category !== "braking");
  tbl.append(el("caption", { text: `Noise and delay experiments (${D.scenario}); precomputed, seeded` }), el("thead", {}, el("tr", {}, ...["Experiment", "value", "controller", "collisions / runs", "worst min gap [m]", "worst max |e| [m]"].map(h => el("th", { scope: "col", text: h })))));
  const tb = el("tbody"); tbl.append(tb);
  for (const r of rows) tb.append(el("tr", {}, el("th", { scope: "row", text: r.category.replace("_", " "), style: "text-align:left;font-weight:400" }), el("td", { text: r.param === "-" ? "nominal" : `${r.param} = ${r.value}` }), el("td", { text: r.controller === "pid_obs" ? "PID" : "LQR + obs." }), el("td", { class: r.collisions ? "bad" : "ok", text: `${r.collisions} / ${r.n_runs}` }), el("td", { text: fmt(r.worst_min_bumper_gap_m, 2) }), el("td", { text: fmt(r.worst_max_abs_e_m, 2) })));
  tbl2.append(el("caption", { text: "Boundary resolution by integration step" }), el("thead", {}, el("tr", {}, ...["step dt [s]", "PID collides up to", "LQR collides up to"].map(h => el("th", { scope: "col", text: h })))));
  const t2 = el("tbody"); tbl2.append(t2);
  for (const dt of b.dts) t2.append(el("tr", {}, el("th", { scope: "row", text: String(dt), style: "text-align:left;font-weight:400" }), el("td", { text: fmt(b.per_dt[String(dt)].pid_obs.collides_up_to, 4) }), el("td", { text: fmt(b.per_dt[String(dt)].lqr_obs.collides_up_to, 4) })));
  draw();
}
