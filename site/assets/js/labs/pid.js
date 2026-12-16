// Flagship lab 1: PID design by pole placement. Everything is analytic or a live linear simulation of the reduced error model.
import * as N from "../numeric.js";
import { el, fmt, slider, Live, readout, verdict, labShell, loadModel } from "./ui.js";

/** e(t) for a constant leader acceleration a (reduced model, ideal derivative, no saturation, e(0) = e'(0) = eta(0) = 0). */
export function pidStep(p, g, a, tEnd = 60, dt = 0.01) {
  const k = p.G_L / p.m;
  const A = [[0, 1, 0], [-k * g.kP, -(p.F_L / p.m) - k * g.kD, -k * g.kI], [1, 0, 0]];
  const sim = N.simulateLinear(A, [0, 1, 0], () => a, [0, 0, 0], tEnd, dt);
  const e = sim.x.map(x => x[0]), u = sim.x.map(x => g.kP * x[0] + g.kD * x[1] + g.kI * x[2]);
  return { t: sim.t, e, u };
}
/** Overshoot (opposite-sign excursion / peak) and the time from the peak to 37 % of it, as in the report's definition. */
export function stepMetrics(t, e) {
  let k = 0; for (let i = 1; i < e.length; i++) if (Math.abs(e[i]) > Math.abs(e[k])) k = i;
  const sgn = Math.sign(e[k]) || 1;
  let opp = 0; for (let i = k; i < e.length; i++) opp = Math.max(opp, -sgn * e[i]);
  let t63 = NaN; for (let i = k; i < e.length; i++) if (Math.abs(e[i]) <= 0.37 * Math.abs(e[k])) { t63 = t[i] - t[k]; break; }
  return { peak: e[k], tPeak: t[k], overshoot: opp / Math.abs(e[k]), t63 };
}

export async function mountPID(host, { base = "" } = {}) {
  const M = await loadModel(base), p = { m: M.plant.m, F_L: M.plant.F_L, G_L: M.plant.G_L }, g0 = M.plant.g;
  const { controls, view } = labShell(host, { title: "PID and pole-placement laboratory", kind: "analytic" });
  const st = { zeta: M.pid.zeta, wn: M.pid.wn, tau0: M.pid.tau0, a: g0 / 3 };
  const s = {};
  s.zeta = slider(controls, { label: "Damping ζ", min: 0.4, max: 2.5, step: 0.05, value: st.zeta, digits: 2, onInput: v => { st.zeta = v; draw(); }, hint: "ζ ≥ 1 gives real poles: no oscillation" });
  s.wn = slider(controls, { label: "Natural frequency ωn", min: 0.1, max: 1.2, step: 0.01, value: st.wn, digits: 2, unit: "rad/s", onInput: v => { st.wn = v; draw(); } });
  s.tau0 = slider(controls, { label: "Fast pole τ₀", min: 0.5, max: 8, step: 0.1, value: st.tau0, digits: 1, unit: "1/s", onInput: v => { st.tau0 = v; draw(); } });
  s.a = slider(controls, { label: "Leader acceleration a_A", min: -g0 / 2, max: g0 / 3, step: 0.05, value: st.a, digits: 2, unit: "m/s²", onInput: v => { st.a = v; draw(); }, hint: "unknown but constant, in [−g/2, +g/3]" });
  const reset = el("button", { class: "btn", type: "button", text: "Reset to the report's design" });
  reset.addEventListener("click", () => { Object.assign(st, { zeta: M.pid.zeta, wn: M.pid.wn, tau0: M.pid.tau0, a: g0 / 3 }); for (const k of Object.keys(s)) s[k].set(st[k]); draw(); });
  controls.append(reset);
  const R = readout(controls, [["kP", "kP"], ["kI", "kI"], ["kD", "kD"], ["poles", "closed-loop poles"], ["tau", "slowest pole: time constant"], ["peak", "peak |e|"], ["t63", "peak to 37 %"], ["ctl", "peak |u| (needs ≤ limits)"]]);
  const verd = el("div", { class: "verdicts", role: "status" }); controls.append(verd);
  const stepChart = new Live(view, { title: "Distance error e(t) after the leader starts accelerating at a_A", xlabel: "time [s]", ylabel: "e [m]", series: [{ name: "e", color: "var(--s1)", x: [0, 1], y: [0, 0] }], xfmt: v => fmt(v, 0), height: 250, summary: "Distance error against time." });
  const poleChart = new Live(view, { title: "Closed-loop poles (s-plane)", xlabel: "real part [1/s]", ylabel: "imaginary part [1/s]", series: [{ name: "poles", color: "var(--s1)", marker: "circle", lines: false, x: [-1], y: [0] }], vlines: [{ x: 0, label: "stability boundary" }], height: 220, summary: "Pole map." });
  const uChart = new Live(view, { title: "Controller output u(t) against the actuator limits", xlabel: "time [s]", ylabel: "u (increment)", series: [{ name: "u", color: "var(--s2)", x: [0, 1], y: [0, 0] }], xfmt: v => fmt(v, 0), height: 200, summary: "Controller output against time with the actuator limits." });
  view.append(el("p", { class: "note", text: "Reduced error model e″ = a_A − (F_L/m) e′ − (G_L/m) u with an ideal derivative and no saturation or observer; the limits are drawn only to show when this design would saturate. Matching the three poles of the cubic (s + τ₀)(s² + 2ζωₙs + ωₙ²) fixes the three gains exactly." }));
  function draw() {
    const g = N.pidGains(p, st), poles = N.pidPoles(p, g);
    const r = pidStep(p, g, st.a), m = stepMetrics(r.t, r.e);
    const slow = poles.reduce((b, z) => (z[0] > b[0] ? z : b), poles[0]);
    R.kP.textContent = fmt(g.kP, 5); R.kI.textContent = fmt(g.kI, 5); R.kD.textContent = fmt(g.kD, 5);
    R.poles.textContent = poles.map(z => z[1] === 0 ? fmt(z[0], 4) : `${fmt(z[0], 4)} ± ${fmt(Math.abs(z[1]), 4)}j`).join(",  ");
    R.tau.textContent = slow[0] < 0 ? `${fmt(-1 / slow[0], 3)} s` : "unstable";
    R.peak.textContent = `${fmt(Math.abs(m.peak), 2)} m at ${fmt(m.tPeak, 2)} s`;
    R.t63.textContent = Number.isFinite(m.t63) ? `${fmt(m.t63, 2)} s` : "not reached";
    const uMax = Math.max(...r.u.map(Math.abs));
    R.ctl.textContent = `${fmt(uMax, 2)}  (limits ${fmt(M.limits.u_min, 1)} … ${fmt(M.limits.u_max, 3)})`;
    const stable = poles.every(z => z[0] < 0), noOver = m.overshoot <= 1e-6, tauOk = stable && Math.abs(-1 / slow[0] - 4.66) <= 0.466;
    verd.replaceChildren(
      verdict(stable, "stable", "unstable"),
      verdict(noOver, "no overshoot (e never crosses zero)", `overshoot ${fmt(m.overshoot * 100, 1)} % of the peak`),
      verdict(tauOk, "slowest time constant within 10 % of 4.66 s", `slowest time constant ${stable ? fmt(-1 / slow[0], 2) + " s" : "n/a"}, target 4.66 s ±10 %`),
      verdict(uMax <= M.limits.u_max && uMax <= -M.limits.u_min, "stays inside the actuator limits", "would saturate: anti-windup needed (lesson 4)"));
    stepChart.set({ series: [{ name: `e(t), a_A = ${fmt(st.a, 2)} m/s²`, color: "var(--s1)", x: r.t.filter((_, i) => i % 10 === 0), y: r.e.filter((_, i) => i % 10 === 0) }], hlines: [{ y: 0, label: "e = 0" }] });
    poleChart.set({ series: [{ name: "closed-loop poles", color: "var(--s1)", marker: "circle", lines: false, r: 6, x: poles.map(z => z[0]), y: poles.map(z => z[1]) }] });
    uChart.set({ series: [{ name: "u(t)", color: "var(--s2)", x: r.t.filter((_, i) => i % 10 === 0), y: r.u.filter((_, i) => i % 10 === 0) }], hlines: [{ y: M.limits.u_max, label: `upper limit ${fmt(M.limits.u_max, 3)}` }, { y: M.limits.u_min, label: "lower limit −1.2" }] });
  }
  draw();
  return { draw, st };
}
