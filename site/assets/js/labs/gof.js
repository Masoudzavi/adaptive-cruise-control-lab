// Flagship lab 4: the Gang of Four. Convention (errata E4/E5): P = G_L/(m s^2 + F_L s) maps u to -e, C maps e to u, L = P C, NEGATIVE feedback.
import * as N from "../numeric.js";
import { lqrDesign } from "./lqr.js";
import { cssVar } from "../common.js";
import { el, fmt, slider, Live, readout, labShell, loadModel } from "./ui.js";
import { svgEl } from "../common.js";

const NAMES = { pid_obs: "PID (gap only, observer rate)", lqr_obs: "LQR + observer (gap only)", pid_ideal_rate: "PID, ideal derivative (reference)" };
const COL = { pid_obs: "var(--s1)", lqr_obs: "var(--s2)", pid_ideal_rate: "var(--s3)" }, DASH = { pid_obs: "", lqr_obs: "7 4", pid_ideal_rate: "2 4" };

export function loops(p, M, st) {
  const g = N.pidGains(p, st), L = N.observerGain(p, -(st.fast + st.slow), st.fast * st.slow);
  const Q = M.lqr.Q_ratio.map((r, i) => [0, 1, 2].map(j => (i === j ? st.alpha * r : 0)));
  const D = lqrDesign(p, Q, st.R, M.lqr.K);
  const ctl = { pid_obs: N.pidObserverSS(p, g, L), lqr_obs: N.lqrObserverSS(p, D.K, L) };
  const C = { pid_obs: w => N.ssFR(ctl.pid_obs, w), lqr_obs: w => N.ssFR(ctl.lqr_obs, w), pid_ideal_rate: w => N.pidFR(g, w) };
  return { g, L, D, ctl, C };
}

export async function mountGoF(host, { base = "" } = {}) {
  const M = await loadModel(base), p = { m: M.plant.m, F_L: M.plant.F_L, G_L: M.plant.G_L };
  const { controls, view } = labShell(host, { title: "Gang-of-Four laboratory", kind: "analytic" });
  const st = { zeta: M.pid.zeta, wn: M.pid.wn, tau0: M.pid.tau0, alpha: M.lqr.alpha_scale, R: M.lqr.R, fast: -M.observer.poles[1], slow: -M.observer.poles[0], k: 1, delay: 0, cursor: 1, show: { pid_obs: true, lqr_obs: true, pid_ideal_rate: false } };
  const s = {}, upd = k => v => { st[k] = v; draw(); };
  s.k = slider(controls, { label: "Loop gain k (multiplies C)", min: 0.05, max: 4, value: 1, log: true, digits: 2, onInput: upd("k"), hint: "below the lower gain margin the loop is unstable" });
  s.delay = slider(controls, { label: "Extra loop delay", min: 0, max: 1.2, step: 0.01, value: 0, digits: 2, unit: "s", onInput: upd("delay") });
  s.cursor = slider(controls, { label: "Cursor frequency", min: 0.01, max: 30, value: 1, log: true, digits: 3, unit: "rad/s", onInput: upd("cursor") });
  s.zeta = slider(controls, { label: "PID damping ζ", min: 0.5, max: 2.5, step: 0.05, value: st.zeta, digits: 2, onInput: upd("zeta") });
  s.wn = slider(controls, { label: "PID frequency ωn", min: 0.1, max: 1.2, step: 0.01, value: st.wn, digits: 2, unit: "rad/s", onInput: upd("wn") });
  s.alpha = slider(controls, { label: "LQR weight scale α", min: 1, max: 1000, value: st.alpha, log: true, digits: 0, onInput: upd("alpha") });
  s.slow = slider(controls, { label: "Observer slow pole (−)", min: 0.5, max: 10, step: 0.1, value: st.slow, digits: 1, onInput: upd("slow") });
  s.fast = slider(controls, { label: "Observer fast pole (−)", min: 0.5, max: 40, step: 0.1, value: st.fast, digits: 1, onInput: upd("fast") });
  const fs = el("fieldset", { class: "controls", style: "border:0;padding:0" }, el("legend", { class: "small muted", text: "Loops shown" }));
  for (const k of Object.keys(NAMES)) { const cb = el("input", { type: "checkbox" }); cb.checked = st.show[k]; cb.addEventListener("change", () => { st.show[k] = cb.checked; draw(); }); fs.append(el("label", {}, cb, " " + NAMES[k])); }
  controls.append(fs);
  const reset = el("button", { class: "btn", type: "button", text: "Reset to the report's design" });
  reset.addEventListener("click", () => { Object.assign(st, { zeta: M.pid.zeta, wn: M.pid.wn, alpha: M.lqr.alpha_scale, slow: -M.observer.poles[0], fast: -M.observer.poles[1], k: 1, delay: 0, cursor: 1 }); for (const k of Object.keys(s)) s[k].set(st[k]); draw(); });
  controls.append(reset);
  // block diagram
  const dg = svgEl("svg", { viewBox: "0 0 460 150", role: "img", "aria-label": "Block diagram: the controller C and plant P in a negative feedback loop. Load disturbance d enters at the plant input, noise n at the measurement. S maps output disturbance to error, T maps reference to output, PS maps d to output, CS maps noise to the input u.", class: "diagram" });
  const t = (x, y, txt, a = "middle", sz = 13) => { const e = svgEl("text", { x, y, "text-anchor": a, fill: "var(--ink)", "font-size": sz }); e.textContent = txt; return e; };
  const box = (x, y, w, h, txt) => { const g = svgEl("g"); g.append(svgEl("rect", { x, y, width: w, height: h, rx: 6, fill: "var(--surface)", stroke: "var(--ink-2)", "stroke-width": 1.5 }), t(x + w / 2, y + h / 2 + 5, txt, "middle", 15)); return g; };
  const ln = (d, arrow = true) => svgEl("path", { d, fill: "none", stroke: "var(--ink-2)", "stroke-width": 1.5, "marker-end": arrow ? "url(#ah)" : "none" });
  const defs = svgEl("defs"); const mk = svgEl("marker", { id: "ah", viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto" }); mk.append(svgEl("path", { d: "M0 0 L10 5 L0 10 z", fill: "var(--ink-2)" })); defs.append(mk); dg.append(defs);
  dg.append(ln("M10 55 H60"), t(14, 45, "r", "start"), svgEl("circle", { cx: 72, cy: 55, r: 12, fill: "none", stroke: "var(--ink-2)", "stroke-width": 1.5 }), t(72, 59, "Σ", "middle", 13), ln("M84 55 H120"), t(100, 47, "e"), box(120, 35, 60, 40, "C"), ln("M180 55 H215"), t(197, 47, "u"),
    svgEl("circle", { cx: 227, cy: 55, r: 12, fill: "none", stroke: "var(--ink-2)", "stroke-width": 1.5 }), t(227, 59, "+", "middle", 15), ln("M227 15 V43"), t(240, 22, "d (load)", "start"), ln("M239 55 H280"), box(280, 35, 60, 40, "P"), ln("M340 55 H430"), t(430, 45, "y", "end"),
    ln("M385 55 V115 H72 V67"), t(230, 108, "measurement (gap) + noise n", "middle", 12), t(78, 100, "−", "start", 16));
  const dgWrap = el("figure", { class: "chart", style: "margin:0" }, el("h3", { text: "Where the four transfer functions act" }), dg,
    el("p", { class: "note", text: "S: output disturbance → error. T: reference → output (and noise → output). PS: load disturbance d → output. CS: noise n (and reference) → control u. With the sign convention of errata E4/E5." }));
  view.append(dgWrap);
  const R = readout(controls, [["cur", "At the cursor"]]);
  const mk4 = (title, ylabel) => new Live(view, { title, xlabel: "frequency [rad/s]", ylabel, logx: true, logy: true, series: [{ name: "x", color: "var(--s1)", x: [1, 10], y: [1, 1] }], xfmt: v => fmt(v, 3), height: 210, summary: `${title} against frequency, log-log.` });
  const cS = mk4("|S(jω)| sensitivity: how errors from output disturbances are amplified", "|S|"), cT = mk4("|T(jω)| complementary sensitivity: tracking and noise → output", "|T|");
  const cPS = mk4("|PS(jω)| load disturbance → output", "|PS|"), cCS = mk4("|CS(jω)| noise → control effort", "|CS|");
  const cL = new Live(view, { title: "Loop gain |L(jω)| [dB]", xlabel: "frequency [rad/s]", ylabel: "dB", logx: true, series: [{ name: "x", color: "var(--s1)", x: [1, 10], y: [1, 1] }], xfmt: v => fmt(v, 3), height: 210, summary: "Loop gain in decibels." });
  const cP = new Live(view, { title: "Loop phase ∠L(jω) [deg]", xlabel: "frequency [rad/s]", ylabel: "degrees", logx: true, series: [{ name: "x", color: "var(--s1)", x: [1, 10], y: [1, 1] }], xfmt: v => fmt(v, 3), height: 210, summary: "Loop phase." });
  const tbl = el("table", { class: "mtable" }); const wrap = el("div", { class: "table-scroll", role: "region", tabindex: "0", "aria-label": "Margins of the loops" }, tbl); view.append(wrap);
  const ws = N.logspace(-2.5, 1.7, 260);
  function draw() {
    const { g, L, D, ctl, C } = loops(p, M, st);
    const ids = Object.keys(NAMES).filter(k => st.show[k]);
    const dl = w => { const a = -w * st.delay; return [Math.cos(a), Math.sin(a)]; };
    const Lf = id => w => N.cmul(N.cscale(N.cmul(N.plantFR(p, w), C[id](w)), st.k), dl(w));
    const gof = id => w => { const Lw = Lf(id)(w), S = N.cdiv([1, 0], N.cadd([1, 0], Lw)), Pw = N.plantFR(p, w), Cw = N.cscale(C[id](w), st.k); return { L: Lw, S, T: N.cmul(Lw, S), PS: N.cmul(Pw, S), CS: N.cmul(Cw, S) }; };
    const mkSeries = key => ids.map(id => ({ name: NAMES[id], color: COL[id], dash: DASH[id], x: ws, y: ws.map(w => N.cabs(gof(id)(w)[key])) }));
    const vl = [{ x: st.cursor, label: `cursor ω = ${fmt(st.cursor, 3)} rad/s` }];
    cS.set({ series: mkSeries("S"), vlines: vl, hlines: [{ y: 1, label: "|S| = 1" }] }); cT.set({ series: mkSeries("T"), vlines: vl, hlines: [{ y: 1, label: "|T| = 1" }] });
    cPS.set({ series: mkSeries("PS"), vlines: vl }); cCS.set({ series: mkSeries("CS"), vlines: vl });
    cL.set({ series: ids.map(id => ({ name: NAMES[id], color: COL[id], dash: DASH[id], x: ws, y: ws.map(w => 20 * Math.log10(N.cabs(Lf(id)(w)))) })), vlines: vl, hlines: [{ y: 0, label: "0 dB" }] });
    cP.set({ series: ids.map(id => { const a0 = N.carg(Lf(id)(ws[0])) * 180 / Math.PI; let off = a0 > 0 ? -360 : 0, prev = a0 + off; return { name: NAMES[id], color: COL[id], dash: DASH[id], x: ws, y: ws.map(w => { let a = N.carg(Lf(id)(w)) * 180 / Math.PI + off; if (a - prev > 180) { off -= 360; a -= 360; } else if (a - prev < -180) { off += 360; a += 360; } prev = a; return a; }) }; }), vlines: vl, hlines: [{ y: -180, label: "−180°" }] });
    tbl.replaceChildren(el("caption", { text: "Peaks, margins and stability at the current gain k and delay" }), el("thead", {}, el("tr", {}, ...["Loop", "Ms", "Mt", "gain crossovers", "phase margin [deg]", "delay margin [s]", "stable at this k, no delay"].map(h => el("th", { scope: "col", text: h })))));
    const tb = el("tbody"); tbl.append(tb);
    let curText = [];
    for (const id of ids) {
      const f = Lf(id), pk = N.peaks(f, ws), cr = N.crossovers(f, ws);
      const sgd = id === "pid_ideal_rate" ? N.pidPoles(p, { kP: g.kP * st.k, kI: g.kI * st.k, kD: g.kD * st.k }) : N.eigenvalues(N.closedLoopMatrix(p, ctl[id], st.k));
      const stable = sgd.every(z => z[0] < 0);
      tb.append(el("tr", {}, el("th", { scope: "row", text: NAMES[id], style: "text-align:left;white-space:normal;font-weight:400" }), el("td", { text: fmt(pk.Ms, 3) }), el("td", { text: fmt(pk.Mt, 3) }),
        el("td", { text: cr.length ? cr.map(c => fmt(c.w, 3)).join(", ") : "none" }), el("td", { text: cr.length ? cr.map(c => fmt(c.phase_margin_deg, 1)).join(", ") : "n/a" }),
        el("td", { text: cr.length ? cr.map(c => fmt(c.delay_margin_s, 3)).join(", ") : "n/a" }), el("td", { text: stable ? "yes" : "NO (right-half-plane pole)" })));
      const q = gof(id)(st.cursor); curText.push(`${NAMES[id].split(" (")[0]}: |S| ${fmt(N.cabs(q.S), 3)}, |T| ${fmt(N.cabs(q.T), 3)}, |PS| ${fmt(N.cabs(q.PS), 4)}, |CS| ${fmt(N.cabs(q.CS), 3)}`);
    }
    R.cur.textContent = curText.join("  |  ") || "no loop selected";
  }
  draw();
  return { draw, st };
}
