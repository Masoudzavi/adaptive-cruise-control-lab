// Compares site/assets/js/numeric.js with the Python results (site/data/model.json, results/margins.json). Run: node tests/js/check_numeric.mjs
import fs from "node:fs";
import * as N from "../../site/assets/js/numeric.js";
const root = new URL("../../", import.meta.url);
const rd = p => JSON.parse(fs.readFileSync(new URL(p, root), "utf8"));
const M = rd("site/data/model.json"), mg = rd("results/margins.json");
let fails = 0;
const chk = (name, got, want, tol) => { const ok = Math.abs(got - want) <= tol * Math.max(1, Math.abs(want)); if (!ok) fails++; console.log(`${ok ? "PASS" : "FAIL"} ${name}: ${got} vs ${want}`); };
const p = { m: M.plant.m, F_L: M.plant.F_L, G_L: M.plant.G_L };

// 1. PID gains from (zeta, wn, tau0) and poles
const g = N.pidGains(p, M.pid);
chk("kP", g.kP, M.pid.kP, 1e-9); chk("kI", g.kI, M.pid.kI, 1e-9); chk("kD", g.kD, M.pid.kD, 1e-9);
const pl = N.pidPoles(p, g).map(z => z[0]).sort((a, b) => a - b);
[-2, -0.74533, -0.21467].forEach((w, i) => chk(`pid pole ${i}`, pl[i], w, 2e-5));
// 2. observer gain
const L = N.observerGain(p, M.observer.poles[0] + M.observer.poles[1], M.observer.poles[0] * M.observer.poles[1]);
chk("L1", L[0], M.observer.L[0], 1e-10); chk("L2", L[1], M.observer.L[1], 1e-10);
// 3. CARE by Newton-Kleinman from a stabilising start
const { A, B } = N.augmented(p);
const Q = [0, 1, 2].map(i => [0, 1, 2].map(j => (i === j ? M.lqr.alpha_scale * M.lqr.Q_ratio[i] : 0)));
const r = N.care(A, B, Q, M.lqr.R, [M.lqr.K.map(v => v * 0.5 + 0.1)].map(row => row));
M.lqr.K.forEach((v, i) => chk(`K${i}`, r.K[0][i], v, 1e-8));
chk("CARE residual", r.residual, 0, 1e-9);
M.lqr.P.forEach((row, i) => row.forEach((v, j) => chk(`P${i}${j}`, r.P[i][j], v, 1e-7)));
// 4. margins and crossovers of the three loops
const ws = N.logspace(-4, 4, 4001);
const loops = {
  pid_ideal_rate: w => N.gangOfFour(N.plantFR(p, w), N.pidFR(g, w)).L,
  pid_obs: (c => w => N.gangOfFour(N.plantFR(p, w), N.ssFR(c, w)).L)(N.pidObserverSS(p, g, L)),
  lqr_obs: (c => w => N.gangOfFour(N.plantFR(p, w), N.ssFR(c, w)).L)(N.lqrObserverSS(p, M.lqr.K, L)),
};
for (const [k, f] of Object.entries(loops)) {
  const cr = N.crossovers(f, ws), pk = N.peaks(f, ws);
  chk(`${k} n crossovers`, cr.length, 1, 0);
  chk(`${k} w_gc`, cr[0].w, mg[k].w_gc, 1e-6); chk(`${k} PM`, cr[0].phase_margin_deg, mg[k].phase_margin_deg, 1e-6);
  chk(`${k} delay margin`, cr[0].delay_margin_s, mg[k].delay_margin_s, 1e-6);
  chk(`${k} Ms`, pk.Ms, mg[k].Ms, 2e-3); chk(`${k} Mt`, pk.Mt, mg[k].Mt, 2e-3);
}
// 5. closed-loop poles of the observer-based loops
const slow = k => Math.max(...N.eigenvalues(N.closedLoopMatrix(p, k === "pid_obs" ? N.pidObserverSS(p, g, L) : N.lqrObserverSS(p, M.lqr.K, L))).map(z => z[0]));
chk("pid_obs slowest pole", slow("pid_obs"), mg.pid_obs.max_real_closed_loop_pole, 1e-6);
chk("lqr_obs slowest pole", slow("lqr_obs"), mg.lqr_obs.max_real_closed_loop_pole, 1e-6);
// 5b. lab step response against the Python requirement assessment (constant leader acceleration, ideal-derivative PID)
const { pidStep, stepMetrics } = await import("../../site/assets/js/labs/pid.js");
const rq = rd("results/p3c_verification.json").requirements.controllers.pid_ideal_rate;
for (const [key, a] of [["a_minus_g_over_2", -M.plant.g / 2], ["a_plus_g_over_3", M.plant.g / 3]]) {
  const r = pidStep(p, g, a, 400), m = stepMetrics(r.t, r.e);
  chk(`lab peak e (${key})`, m.peak, rq[key].peak_e_m, 2e-3); chk(`lab t63 (${key})`, m.t63, rq[key].t63_after_peak_s, 0.02);
  chk(`lab overshoot (${key})`, m.overshoot, rq[key].opposite_excursion_fraction, 1e-6);
}
// 5c. Lyapunov quantities of the design against Python (tau_bound, kappa) and the energy identity along a trajectory
const { lqrDesign } = await import("../../site/assets/js/labs/lqr.js");
const Dz = lqrDesign(p, Q, M.lqr.R, M.lqr.K);
chk("tau_bound", Dz.tauBound, M.lqr.tau_bound, 1e-9);
const sim = N.simulateLinear(Dz.Acl, [0, 0, 0], () => 0, [4, 2, 6], 20, 0.001);
const Vq = x => x.reduce((s, xi, i) => s + xi * Dz.P[i].reduce((q, pij, j) => q + pij * x[j], 0), 0);
const dV = (Vq(sim.x[2001]) - Vq(sim.x[1999])) / (2 * 0.001), x = sim.x[2000];
const pred = -x.reduce((s, xi, i) => s + xi * Dz.Qb[i].reduce((q, v, j) => q + v * x[j], 0), 0);
chk("V-dot = -x'(Q+K'RK)x along a trajectory", dV, pred, 1e-6);
// 5d. observer lab: steady-state formula of the derivation against the Python value (-3.7342 m/s at standstill) and its sign
const { observerErrorModel, steadyError } = await import("../../site/assets/js/labs/observer.js");
const em = observerErrorModel(p, M.observer.poles[0] + M.observer.poles[1], M.observer.poles[0] * M.observer.poles[1]);
const dss = (p.G_L / p.m) * M.limits.u_min, ess = steadyError(em.Aerr, dss);
const pv = rd("results/p3c_verification.json").observer_error;
chk("standstill error (true - estimate), derivation", ess[1], pv.err_ss_formula[1], 1e-9); chk("standstill error component e", ess[0], pv.err_ss_formula[0], 1e-9);
if (!(ess[1] < 0)) { fails++; console.log("FAIL sign convention"); } else console.log("PASS sign: true - estimate is negative at standstill");
// 5e. the GoF lab's loops reproduce the Python margins with the default sliders
const { loops: gofLoops } = await import("../../site/assets/js/labs/gof.js");
const lp = gofLoops(p, M, { zeta: M.pid.zeta, wn: M.pid.wn, tau0: M.pid.tau0, alpha: M.lqr.alpha_scale, R: M.lqr.R, fast: 6, slow: 2 });
const Lfun = id => w => N.cmul(N.plantFR(p, w), lp.C[id](w));
for (const id of ["pid_obs", "lqr_obs", "pid_ideal_rate"]) { const cr = N.crossovers(Lfun(id), ws)[0]; chk(`gof lab ${id} delay margin`, cr.delay_margin_s, mg[id].delay_margin_s, 1e-6); }
// 6. negative control: a wrong sign must be detected (positive feedback makes the PID loop unstable)
const bad = N.pidPoles(p, { kP: -g.kP, kI: -g.kI, kD: -g.kD });
const unstable = bad.some(z => z[0] > 0); if (!unstable) fails++; console.log(`${unstable ? "PASS" : "FAIL"} negative control: negated gains give a right-half-plane pole`);
console.log(fails ? `${fails} FAILED` : "all passed"); process.exit(fails ? 1 : 0);
