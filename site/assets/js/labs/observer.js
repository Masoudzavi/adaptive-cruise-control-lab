// Flagship lab 3: observer and state estimation. Error convention everywhere: err = TRUE - ESTIMATE.
//   err' = (Ao - L Co) err + [0, 1]' delta(t),   delta = e'' + (F_L/m) e' + (G_L/m) u   (what the observer's model leaves out)
import * as N from "../numeric.js";
import { getJSON, K } from "../common.js";
import { el, fmt, slider, Live, readout, verdict, labShell, loadModel } from "./ui.js";

export function observerErrorModel(p, sum, prod) {
  const L = N.observerGain(p, sum, prod), { Ao, Co } = N.plantMatrices(p);
  const Aerr = Ao.map((r, i) => r.map((v, j) => v - L[i] * Co[0][j]));
  return { L, Aerr, poles: N.eigenvalues(Aerr) };
}
/** Steady-state error for a constant delta: err_ss = -Aerr^-1 [0, 1]' delta. */
export const steadyError = (Aerr, delta) => N.solve(Aerr, [0, -delta]);
/** |H(jw)| from measurement noise to the estimated rate: [0 1] (jwI - Aerr)^-1 L. */
export function noiseGain(Aerr, L, w) {
  const M = Aerr.map((r, i) => r.map((v, j) => (i === j ? [-v, w] : [-v, 0])));
  const x = N.csolve(M, L.map(v => [v, 0]));
  return N.cabs(x[1]);
}

// scenario timing of the selector below, used both by the simulation and by its labels
const OBS_T0 = 2, OBS_DUR = 6, W_PROBE = 10;

export async function mountObserver(host, { base = "" } = {}) {
  const M = await loadModel(base), p = { m: M.plant.m, F_L: M.plant.F_L, G_L: M.plant.G_L };
  const O = await getJSON(base + "data/observer.json");
  const { controls, view } = labShell(host, { title: "Observer laboratory", kind: "analytic" });
  const st = { fast: -M.observer.poles[1], slow: -M.observer.poles[0], src: "braking", amp: 1 };
  const s = {};
  s.slow = slider(controls, { label: "Slow observer pole (−)", min: 0.5, max: 10, step: 0.1, value: st.slow, digits: 1, unit: "1/s", onInput: v => { st.slow = v; draw(); } });
  s.fast = slider(controls, { label: "Fast observer pole (−)", min: 0.5, max: 40, step: 0.1, value: st.fast, digits: 1, unit: "1/s", onInput: v => { st.fast = v; draw(); }, hint: "faster poles track better but amplify measurement noise" });
  const sel = el("select", { id: "obs-src" });
  [["none", "Model exact (δ = 0): only the start-up error"], ["braking", `Leader brakes at −${K.a_brake_mps2} m/s² for ${OBS_DUR} s (unknown a_A)`], ["speed", `Leader at ${K.v_cruise_mps} m/s: omitted term (F_L/m)(v_A − v₀)`], ["standstill", "Standstill with the lowest command held (δ = G_L u_min / m)"]].forEach(([v, t]) => sel.append(el("option", { value: v, text: t })));
  sel.value = st.src; sel.addEventListener("change", () => { st.src = sel.value; draw(); });
  controls.append(el("div", { class: "sl" }, el("label", { for: "obs-src", text: "What the observer does not know" }), sel));
  s.amp = slider(controls, { label: "Size of the unknown (×)", min: 0, max: 2, step: 0.05, value: 1, digits: 2, onInput: v => { st.amp = v; draw(); } });
  const R = readout(controls, [["L", "L = [l₁, l₂]"], ["poles", "error poles (A − LC)"], ["delta", "forcing δ"], ["ss", "steady error (true − estimate) in ė"], ["pk", "largest |err ė| in the run"], ["noise", `noise gain at ${W_PROBE} rad/s`]]);
  const verd = el("div", { class: "verdicts", role: "status" }); controls.append(verd);
  const errC = new Live(view, { title: "Estimation error in the spacing rate, true − estimate", xlabel: "time [s]", ylabel: "m/s", series: [{ name: "err ė", color: "var(--s2)", x: [0, 1], y: [0, 0] }], height: 230, xfmt: v => fmt(v, 0), summary: "Estimation error against time." });
  const nC = new Live(view, { title: "Measurement-noise gain: gap noise → estimated rate", xlabel: "frequency [rad/s]", ylabel: "|H(jω)|", logx: true, logy: true, series: [{ name: "now", color: "var(--s1)", x: [1, 10], y: [1, 1] }], height: 210, xfmt: v => fmt(v, 2), summary: "Noise gain against frequency." });
  const c = "lqr_obs", S = O.series[c], aft = O.windows.find(w => w.controller === c && w.name.startsWith("after"));
  new Live(view, { title: "Verified replay (precomputed): LQR + observer, realistic stop, nonlinear model", xlabel: "time [s]", ylabel: "spacing rate [m/s]", xfmt: v => fmt(v, 0), height: 230,
    series: [{ name: "true rate", color: "var(--leader)", dash: "10 3 2 3", x: O.t, y: S.true_rate }, { name: "observer estimate", color: "var(--s2)", dash: "7 4", x: O.t, y: S.estimate }],
    hlines: [{ y: 0, label: "0: true rate at rest" }], vlines: [{ x: aft.t0, label: "after the stop starts" }], summary: "True and estimated spacing rate in the verified nonlinear run." }).set({ series: [{ name: "true rate", color: "var(--leader)", dash: "10 3 2 3", x: O.t, y: S.true_rate }, { name: "observer estimate", color: "var(--s2)", dash: "7 4", x: O.t, y: S.estimate }], hlines: [{ y: 0, label: "0: true rate at rest" }], vlines: [{ x: aft.t0, label: "after the stop starts" }] });
  view.append(el("p", { class: "note", text: `In the verified run the estimate reads ${fmt(aft.max_abs_error_mps, 2)} m/s while the cars stand still: this is the standstill row of the selector above, with the default poles.` }));
  function delta(t) {
    const k = st.amp;
    if (st.src === "none") return 0;
    if (st.src === "braking") return t >= OBS_T0 && t < OBS_T0 + OBS_DUR ? -K.a_brake_mps2 * k : 0;
    if (st.src === "speed") return t >= OBS_T0 ? (p.F_L / p.m) * (K.v_cruise_mps - M.plant.v_lin) * k : 0;
    return t >= OBS_T0 ? (p.G_L / p.m) * M.limits.u_min * k : 0;
  }
  function draw() {
    const em = observerErrorModel(p, -(st.fast + st.slow), st.fast * st.slow);
    const sim = N.simulateLinear(em.Aerr, [0, 1], delta, st.src === "none" ? [0.5 * st.amp + 0.0, 1.0 * st.amp] : [0, 0], 20, 0.01);
    const e2 = sim.x.map(x => x[1]), t = sim.t, k = (a) => a.filter((_, i) => i % 5 === 0);
    const stable = em.poles.every(z => z[0] < 0), dss = delta(19);
    const ss = stable ? steadyError(em.Aerr, dss)[1] : NaN;
    R.L.textContent = `[${fmt(em.L[0], 4)}, ${fmt(em.L[1], 4)}]`;
    R.poles.textContent = em.poles.map(z => fmt(z[0], 3)).join(", ");
    R.delta.textContent = `${fmt(dss, 3)} m/s² (late value)`;
    R.ss.textContent = Number.isFinite(ss) ? `${fmt(ss, 3)} m/s` : "n/a";
    R.pk.textContent = `${fmt(Math.max(...e2.map(Math.abs)), 3)} m/s`;
    R.noise.textContent = fmt(noiseGain(em.Aerr, em.L, W_PROBE), 3);
    verd.replaceChildren(verdict(stable, "error dynamics stable", "unstable"),
      verdict(st.src === "none" || Math.abs(ss) < 0.05, "error returns to zero", `a constant unknown leaves a permanent bias of ${fmt(ss, 2)} m/s`));
    errC.set({ series: [{ name: "err ė = true − estimate", color: "var(--s2)", x: k(t), y: k(e2) }, { name: "err e", color: "var(--s1)", dash: "6 4", x: k(t), y: k(sim.x.map(x => x[0])) }], hlines: [{ y: 0, label: "zero error" }] });
    const ws = N.logspace(-1, 2, 80);
    nC.set({ series: [{ name: "these poles", color: "var(--s1)", x: ws, y: ws.map(w => noiseGain(em.Aerr, em.L, w)) }, (() => { const d = observerErrorModel(p, M.observer.poles[0] + M.observer.poles[1], M.observer.poles[0] * M.observer.poles[1]); return { name: "report's poles {−2, −6}", color: "var(--s3)", dash: "2 4", x: ws, y: ws.map(w => noiseGain(d.Aerr, d.L, w)) }; })()] });
  }
  draw();
  return { draw, st };
}
