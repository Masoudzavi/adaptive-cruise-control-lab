// Flagship lab 2: LQR, the Riccati equation and the Lyapunov geometry (3-D level sets of V = x'Px). Live: the CARE is solved in the browser.
import * as N from "../numeric.js";
import { cssVar, reducedMotion } from "../common.js";
import { el, fmt, slider, Live, readout, verdict, labShell, loadModel } from "./ui.js";

export function lqrDesign(p, Q, R, K0) {
  const { A, B } = N.augmented(p);
  const r = N.care(A, B, Q, R, [K0]);
  const K = r.K[0], Acl = N.sub(A, N.mul(B, [K])), poles = N.eigenvalues(Acl);
  const Qb = N.add(Q, N.scale(N.mul(N.T([K]), [K]), R));
  const eP = N.eigSym(r.P), eQ = N.eigSym(Qb);
  return { A, B, P: r.P, K, Acl, poles, Qb, lamP: eP.values, vecP: eP.vectors, lamQb: eQ.values, residual: r.residual,
    tauBound: 2 * eP.values[2] / eQ.values[0], kappa: Math.sqrt(eP.values[2] / eP.values[0]) };
}

const quad = (P, x) => x.reduce((s, xi, i) => s + xi * P[i].reduce((q, pij, j) => q + pij * x[j], 0), 0);

export async function mountLQR(host, { base = "" } = {}) {
  const M = await loadModel(base), p = { m: M.plant.m, F_L: M.plant.F_L, G_L: M.plant.G_L };
  const { controls, view } = labShell(host, { title: "LQR and Lyapunov geometry laboratory", kind: "analytic" });
  const st = { alpha: M.lqr.alpha_scale, R: M.lqr.R, q: [1, 1, 1], x0: [4, 2, 6], yaw: 0.9, pitch: 0.45, zoom: 1, t: 0 };
  const s = {};
  s.alpha = slider(controls, { label: "State weight scale α (Q = α·diag)", min: 1, max: 1000, value: st.alpha, log: true, digits: 0, onInput: v => { st.alpha = v; solve(); }, hint: "bigger α: the controller cares more about the error than about effort" });
  s.R = slider(controls, { label: "Input weight R", min: 1, max: 200, value: st.R, log: true, digits: 1, onInput: v => { st.R = v; solve(); }, hint: "bigger R: gentler, slower control" });
  ["e", "ė", "η"].forEach((n, i) => { s["q" + i] = slider(controls, { label: `Relative weight on ${n}`, min: 0.1, max: 10, value: 1, log: true, digits: 2, onInput: v => { st.q[i] = v; solve(); } }); });
  ["e₀ [m]", "ė₀ [m/s]", "η₀ [m·s]"].forEach((n, i) => { s["x" + i] = slider(controls, { label: `Initial ${n}`, min: -10, max: 10, step: 0.5, value: st.x0[i], digits: 1, onInput: v => { st.x0[i] = v; simulate(); } }); });
  s.yaw = slider(controls, { label: "View: rotate", min: -3.1, max: 3.1, step: 0.05, value: st.yaw, digits: 2, onInput: v => { st.yaw = v; paint(); } });
  s.pitch = slider(controls, { label: "View: tilt", min: -1.4, max: 1.4, step: 0.05, value: st.pitch, digits: 2, onInput: v => { st.pitch = v; paint(); } });
  s.zoom = slider(controls, { label: "View: zoom", min: 0.5, max: 3, step: 0.05, value: 1, digits: 2, unit: "×", onInput: v => { st.zoom = v; paint(); } });
  s.t = slider(controls, { label: "Time", min: 0, max: 30, step: 0.1, value: 0, digits: 1, unit: "s", onInput: v => { st.t = v; paint(); } });
  const play = el("button", { class: "btn", type: "button", text: "Play" }), rst = el("button", { class: "btn", type: "button", text: "Reset to the report's design" });
  const rview = el("button", { class: "btn", type: "button", text: "Reset view" });
  controls.append(el("div", { class: "lab-row" }, play, rview, rst));
  const R = readout(controls, [["K", "K = R⁻¹BᵀP"], ["poles", "closed-loop poles"], ["lam", "eigenvalues of P"], ["kappa", "√(λmax/λmin) of P"], ["tau", "energy bound τ = 2λmax(P)/λmin(Q̄)"], ["res", "CARE residual"]]);
  const verd = el("div", { class: "verdicts", role: "status" }); controls.append(verd);
  const cv = el("canvas", { class: "view3d", width: 640, height: 360, tabindex: "0", role: "img", "aria-label": "Three-dimensional view of the Lyapunov level set and the state trajectory. Drag or use the arrow keys to turn it, the mouse wheel, pinch or the plus and minus keys to zoom, and zero to reset the view; the same controls exist as sliders." });
  const cap = el("p", { class: "note", id: "cap3d" });
  view.append(el("h3", { text: "The energy bowl: V(x) = xᵀPx in the state space (e, ė, η)" }), cv, cap);
  const vChart = new Live(view, { title: "Lyapunov energy V(t) and its guaranteed decay (log scale)", xlabel: "time [s]", ylabel: "V", logy: true, series: [{ name: "V", color: "var(--s1)", x: [0, 1], y: [1, 1] }], height: 230, xfmt: v => fmt(v, 0), summary: "Lyapunov energy against time." });
  const poleChart = new Live(view, { title: "Closed-loop poles of A − BK", xlabel: "real part [1/s]", ylabel: "imaginary part [1/s]", series: [{ name: "poles", color: "var(--s2)", marker: "square", lines: false, x: [-1], y: [0] }], vlines: [{ x: 0, label: "stability boundary" }], height: 200, summary: "Pole map." });
  let D, traj, V, tmax = 30;
  function solve() {
    const q = M.lqr.Q_ratio.map((r, i) => st.alpha * r * st.q[i]);
    try { D = lqrDesign(p, [[q[0], 0, 0], [0, q[1], 0], [0, 0, q[2]]], st.R, M.lqr.K); } catch (err) { verd.replaceChildren(verdict(false, "", `Riccati solver failed: ${err.message}`)); return; }
    R.K.textContent = `[${D.K.map(v => fmt(v, 4)).join(", ")}]`;
    R.poles.textContent = D.poles.map(z => z[1] === 0 ? fmt(z[0], 4) : `${fmt(z[0], 4)} ± ${fmt(Math.abs(z[1]), 4)}j`).filter((v, i, a) => a.indexOf(v) === i).join(",  ");
    R.lam.textContent = D.lamP.map(v => v.toExponential(2)).join(",  ");
    R.kappa.textContent = fmt(D.kappa, 2); R.tau.textContent = `${fmt(D.tauBound, 1)} s`; R.res.textContent = D.residual.toExponential(1);
    poleChart.set({ series: [{ name: "poles of A − BK", color: "var(--s2)", marker: "square", lines: false, r: 6, x: D.poles.map(z => z[0]), y: D.poles.map(z => z[1]) }] });
    simulate();
  }
  function simulate() {
    if (!D) return;
    const sim = N.simulateLinear(D.Acl, [0, 0, 0], () => 0, st.x0, tmax, 0.02);
    traj = sim; V = sim.x.map(x => quad(D.P, x));
    let mono = true; for (let i = 1; i < V.length; i++) if (V[i] > V[i - 1] * (1 + 1e-9) + 1e-12) mono = false;
    const rate = D.lamQb[0] / D.lamP[2];
    const stable = D.poles.every(z => z[0] < 0), complex = D.poles.some(z => z[1] !== 0);
    verd.replaceChildren(verdict(stable, "stable: all poles in the left half-plane", "unstable"), verdict(mono, "V decreases at every step", "V is not monotone"),
      verdict(!complex, "real poles: no overshoot of e in a step", "complex slow poles: e can overshoot (the report claimed real poles)"));
    const step = 5, ts = sim.t.filter((_, i) => i % step === 0), Vs = V.filter((_, i) => i % step === 0);
    vChart.set({ series: [{ name: "V(t) along the trajectory", color: "var(--s1)", x: ts, y: Vs.map(v => Math.max(v, 1e-9)) },
      { name: "guaranteed bound V(0)·exp(−t·λmin(Q̄)/λmax(P))", color: "var(--s3)", dash: "6 4", x: ts, y: ts.map(t => Math.max(V[0] * Math.exp(-rate * t), 1e-9)) }] });
    cap.textContent = `The surface is the level set V = ${fmt(V[0], 1)} through the starting point (the shaded surface); the orange rings are the level set the state is on now (V = ${fmt(V[Math.min(V.length - 1, Math.round(st.t / 0.02))], 2)}). The path always crosses to smaller level sets: that is what V̇ = −xᵀ(Q + KᵀRK)x < 0 means. Each axis is scaled to the size of the starting level set.`;
    paint();
  }
  // ---- 3-D drawing (orthographic projection, no libraries)
  function paint() {
    if (!D || !traj) return;
    if (!(V[0] > 1e-9)) { const c2 = cv.getContext("2d"); c2.clearRect(0, 0, cv.width, cv.height); c2.fillStyle = cssVar("--ink-2") || "#888"; c2.font = "15px system-ui,sans-serif"; c2.fillText("The starting state is the origin: there is nothing to draw (V = 0).", 16, 30); return; }
    const ctx = cv.getContext("2d"), W = cv.width = Math.max(300, Math.round(cv.clientWidth || 640)), H = cv.height = Math.round(W * 0.56);
    const ink = cssVar("--ink-2") || "#888", acc = cssVar("--s1") || "#2a9", acc2 = cssVar("--s2") || "#e80", grid = cssVar("--grid") || "#8884";
    ctx.clearRect(0, 0, W, H);
    const c0 = V[0], k = Math.min(V.length - 1, Math.round(st.t / 0.02)), c1 = Math.max(V[k], 1e-12);
    const Pinv = N.solve(D.P, N.eye(3)), h = [0, 1, 2].map(i => Math.sqrt(c0 * Pinv[i][i]));      // half-extent of the starting level set per axis
    const cy = Math.cos(st.yaw), sy = Math.sin(st.yaw), cp = Math.cos(st.pitch), sp = Math.sin(st.pitch);
    const proj = x => { const u = [x[0] / h[0], x[1] / h[1], x[2] / h[2]]; const a = [cy * u[0] - sy * u[1], sy * u[0] + cy * u[1], u[2]]; return [a[0], cp * a[2] - sp * a[1]]; };
    const S = Math.min(W, H) * 0.34 * st.zoom, X = q => W / 2 + q[0] * S, Y = q => H / 2 - q[1] * S;
    const line = (pts, col, wd, dash = []) => { ctx.beginPath(); pts.forEach((q, i) => (i ? ctx.lineTo(X(q), Y(q)) : ctx.moveTo(X(q), Y(q)))); ctx.strokeStyle = col; ctx.lineWidth = wd; ctx.setLineDash(dash); ctx.stroke(); ctx.setLineDash([]); };
    // axes
    [["e", 0], ["ė", 1], ["η", 2]].forEach(([n, i]) => { const e1 = [0, 0, 0], e2 = [0, 0, 0]; e1[i] = -h[i] * 1.15; e2[i] = h[i] * 1.15; line([proj(e1), proj(e2)], ink, 1); const q = proj(e2); ctx.fillStyle = ink; ctx.font = "13px system-ui,sans-serif"; ctx.fillText(`${n} ±${fmt(h[i], 1)}`, X(q) + 4, Y(q) - 4); });
    // level-set wireframe for level c: three families of rings (a coordinate-plane section through the principal frame)
    const ring = (c, col, wd, dash) => {
      const ax = [0, 1, 2].map(i => ({ r: Math.sqrt(c / D.lamP[i]), v: [0, 1, 2].map(j => D.vecP[j][i]) }));
      for (const [a, b, d] of [[0, 1, 2], [0, 2, 1], [1, 2, 0]]) for (const t of [0, 0.5, -0.5]) {
        const pts = [], sc = Math.sqrt(1 - t * t);
        for (let j = 0; j <= 48; j++) { const f = j / 48 * 2 * Math.PI; pts.push(proj([0, 1, 2].map(m => sc * Math.cos(f) * ax[a].r * ax[a].v[m] + sc * Math.sin(f) * ax[b].r * ax[b].v[m] + t * ax[d].r * ax[d].v[m]))); }
        line(pts, col, wd, dash);
      }
    };
    // shaded translucent surface of the starting level set: depth-sorted quads (painter's algorithm), light from the viewer
    const shade = (c, alpha) => {
      const ax = [0, 1, 2].map(i => ({ r: Math.sqrt(c / D.lamP[i]), v: [0, 1, 2].map(j => D.vecP[j][i]) }));
      const pt = (th, ph) => { const d = [Math.sin(ph) * Math.cos(th), Math.sin(ph) * Math.sin(th), Math.cos(ph)]; return [0, 1, 2].map(m => d[0] * ax[0].r * ax[0].v[m] + d[1] * ax[1].r * ax[1].v[m] + d[2] * ax[2].r * ax[2].v[m]); };
      const dep = x => { const u = [x[0] / h[0], x[1] / h[1], x[2] / h[2]]; return sp * (cy * u[0] - sy * u[1]) + cp * (sy * u[0] + cy * u[1]); };
      const NT = 28, NP = 14, quads = [];
      for (let i = 0; i < NT; i++) for (let j = 0; j < NP; j++) {
        const t0 = i / NT * 2 * Math.PI, t1 = (i + 1) / NT * 2 * Math.PI, p0 = j / NP * Math.PI, p1 = (j + 1) / NP * Math.PI;
        const q = [pt(t0, p0), pt(t1, p0), pt(t1, p1), pt(t0, p1)];
        const mid = [0, 1, 2].map(m => (q[0][m] + q[1][m] + q[2][m] + q[3][m]) / 4);
        quads.push({ q, d: dep(mid) });
      }
      quads.sort((m, n) => m.d - n.d);
      const rgb = (acc.startsWith("#") && acc.length === 7) ? [1, 3, 5].map(i => parseInt(acc.slice(i, i + 2), 16)) : [37, 125, 224];
      for (const { q, d } of quads) {
        const lit = 0.5 + 0.5 * Math.max(-1, Math.min(1, d));
        ctx.beginPath(); q.map(proj).forEach((z, i) => (i ? ctx.lineTo(X(z), Y(z)) : ctx.moveTo(X(z), Y(z)))); ctx.closePath();
        ctx.fillStyle = `rgba(${rgb[0]},${rgb[1]},${rgb[2]},${(alpha * (0.5 + lit)).toFixed(3)})`; ctx.fill();
      }
    };
    shade(c0, 0.2);
    // principal axes of P with eigenvalue labels
    [0, 1, 2].forEach(i => { const r = Math.sqrt(c0 / D.lamP[i]), v = [0, 1, 2].map(j => D.vecP[j][i] * r); line([proj(v.map(z => -z)), proj(v)], ink, 1.2, [2, 3]); });
    ctx.fillStyle = ink; ctx.font = "12px system-ui,sans-serif"; ctx.textAlign = "right"; D.lamP.forEach((l, i) => ctx.fillText(`principal axis ${i + 1}: λ(P) = ${fmt(l, 2)}`, W - 12, 22 + 16 * i)); ctx.textAlign = "left";
    ring(c0, grid, 1);
    if (c1 < c0 * 0.999) ring(c1, acc2, 1.6);
    // trajectory
    line(traj.x.filter((_, i) => i % 3 === 0).map(proj), ink, 1.4, [4, 4]);   // the whole path, faint
    const pts = traj.x.filter((_, i) => i % 3 === 0 && i <= k + 2).map(proj);
    if (pts.length > 1) line(pts, acc, 2.4);
    const now = proj(traj.x[k]); ctx.beginPath(); ctx.arc(X(now), Y(now), 5, 0, 7); ctx.fillStyle = acc; ctx.fill();
    const st0 = proj(traj.x[0]); ctx.beginPath(); ctx.arc(X(st0), Y(st0), 4, 0, 7); ctx.strokeStyle = ink; ctx.lineWidth = 2; ctx.stroke();
    ctx.fillStyle = cssVar("--ink") || ink; ctx.font = "600 13px system-ui,sans-serif"; ctx.fillText(`V(x) = ${fmt(c1, 1)} of ${fmt(c0, 1)} (cost still to pay)`, 12, 22);
    ctx.font = "12px system-ui,sans-serif"; ctx.fillStyle = ink; ctx.fillText("shaded: V = V(x\u2080)   orange rings: current level set   blue: trajectory", 12, H - 10);
  }
  new ResizeObserver(paint).observe(cv); document.addEventListener("themechange", paint);
  cv.addEventListener("keydown", e => { const d = { ArrowLeft: [-0.1, 0], ArrowRight: [0.1, 0], ArrowUp: [0, 0.08], ArrowDown: [0, -0.08] }[e.key]; if (e.key === "+" || e.key === "=") { e.preventDefault(); st.zoom = clampZoom(st.zoom * 1.1); setView(); return; } if (e.key === "-") { e.preventDefault(); st.zoom = clampZoom(st.zoom / 1.1); setView(); return; } if (e.key === "0") { e.preventDefault(); Object.assign(st, { yaw: 0.9, pitch: 0.45, zoom: 1 }); setView(); return; } if (d) { e.preventDefault(); st.yaw += d[0]; st.pitch = Math.max(-1.4, Math.min(1.4, st.pitch + d[1])); s.yaw.set(st.yaw); s.pitch.set(st.pitch); paint(); } });
  const setView = () => { s.yaw.set(Math.max(-3.1, Math.min(3.1, st.yaw))); s.pitch.set(st.pitch); s.zoom.set(st.zoom); paint(); };
  const clampZoom = z => Math.max(0.5, Math.min(3, z));
  const ptrs = new Map(); let pinch0 = null;
  cv.addEventListener("pointerdown", e => { ptrs.set(e.pointerId, [e.clientX, e.clientY]); cv.setPointerCapture(e.pointerId); if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; pinch0 = { d: Math.hypot(a[0] - b[0], a[1] - b[1]), z: st.zoom }; } });
  cv.addEventListener("pointermove", e => {
    if (!ptrs.has(e.pointerId)) return;
    const prev = ptrs.get(e.pointerId); ptrs.set(e.pointerId, [e.clientX, e.clientY]);
    if (ptrs.size >= 2 && pinch0) { const [a, b] = [...ptrs.values()]; st.zoom = clampZoom(pinch0.z * Math.hypot(a[0] - b[0], a[1] - b[1]) / Math.max(pinch0.d, 1)); setView(); return; }
    st.yaw += (e.clientX - prev[0]) * 0.01; st.pitch = Math.max(-1.4, Math.min(1.4, st.pitch + (e.clientY - prev[1]) * 0.01)); setView();
  });
  const up = e => { ptrs.delete(e.pointerId); if (ptrs.size < 2) pinch0 = null; };
  cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
  cv.addEventListener("wheel", e => { e.preventDefault(); st.zoom = clampZoom(st.zoom * Math.exp(-e.deltaY * 0.0015)); setView(); }, { passive: false });
  cv.addEventListener("dblclick", () => { Object.assign(st, { yaw: 0.9, pitch: 0.45, zoom: 1 }); setView(); });
  rview.addEventListener("click", () => { Object.assign(st, { yaw: 0.9, pitch: 0.45, zoom: 1 }); setView(); });
  let timer = null;
  const stop = () => { clearInterval(timer); timer = null; play.textContent = "Play"; };
  play.addEventListener("click", () => {
    if (timer) return stop();
    if (reducedMotion()) { st.t = tmax; s.t.set(tmax); paint(); return; }
    play.textContent = "Pause"; if (st.t >= tmax) st.t = 0;
    timer = setInterval(() => { st.t = Math.min(tmax, st.t + 0.15); s.t.set(st.t); paint(); if (st.t >= tmax) stop(); }, 40);
  });
  rst.addEventListener("click", () => { Object.assign(st, { alpha: M.lqr.alpha_scale, R: M.lqr.R, q: [1, 1, 1], x0: [4, 2, 6], t: 0 }); s.alpha.set(st.alpha); s.R.set(st.R); [0, 1, 2].forEach(i => { s["q" + i].set(1); s["x" + i].set(st.x0[i]); }); s.t.set(0); solve(); });
  solve();
  return { solve, st, get design() { return D; } };
}
