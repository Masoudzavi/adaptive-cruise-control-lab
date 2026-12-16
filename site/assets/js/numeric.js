// Small, dependency-free numerical toolkit for the interactive laboratories (runs in the browser and in Node).
// Everything here is analytic or computed live from the linear model; tests/js/check_numeric.mjs compares it with the Python results
// (gains, poles, CARE solution, margins), so the laboratories are checked against the verified simulator, not against themselves.

// ---------- complex numbers as [re, im]
export const cadd = (a, b) => [a[0] + b[0], a[1] + b[1]];
export const csub = (a, b) => [a[0] - b[0], a[1] - b[1]];
export const cmul = (a, b) => [a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0]];
export const cdiv = (a, b) => { const d = b[0] * b[0] + b[1] * b[1]; return [(a[0] * b[0] + a[1] * b[1]) / d, (a[1] * b[0] - a[0] * b[1]) / d]; };
export const cabs = a => Math.hypot(a[0], a[1]);
export const carg = a => Math.atan2(a[1], a[0]);
export const cscale = (a, s) => [a[0] * s, a[1] * s];

// ---------- real matrices (arrays of rows)
export const zeros = (n, m = n) => Array.from({ length: n }, () => new Array(m).fill(0));
export const eye = n => { const I = zeros(n); for (let i = 0; i < n; i++) I[i][i] = 1; return I; };
export const T = A => A[0].map((_, j) => A.map(r => r[j]));
export const mul = (A, B) => A.map(r => B[0].map((_, j) => r.reduce((s, v, k) => s + v * B[k][j], 0)));
export const add = (A, B) => A.map((r, i) => r.map((v, j) => v + B[i][j]));
export const sub = (A, B) => A.map((r, i) => r.map((v, j) => v - B[i][j]));
export const scale = (A, s) => A.map(r => r.map(v => v * s));
export const col = v => v.map(x => [x]);

/** Solve A x = b (real, partial pivoting). b may be a vector or a matrix with several columns. */
export function solve(A, b) {
  const n = A.length, vec = !Array.isArray(b[0]);
  const M = A.map((r, i) => [...r, ...(vec ? [b[i]] : b[i])]);
  for (let c = 0; c < n; c++) {
    let p = c;
    for (let r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r;
    if (Math.abs(M[p][c]) < 1e-300) throw new Error("singular matrix");
    [M[c], M[p]] = [M[p], M[c]];
    for (let r = 0; r < n; r++) if (r !== c) { const f = M[r][c] / M[c][c]; for (let k = c; k < M[r].length; k++) M[r][k] -= f * M[c][k]; }
  }
  const X = M.map((r, i) => r.slice(n).map(v => v / M[i][i]));
  return vec ? X.map(r => r[0]) : X;
}

/** Complex linear solve (A and b as arrays of [re, im]); b is a vector. */
export function csolve(A, b) {
  const n = A.length;
  const M = A.map((r, i) => [...r, b[i]]);
  for (let c = 0; c < n; c++) {
    let p = c;
    for (let r = c + 1; r < n; r++) if (cabs(M[r][c]) > cabs(M[p][c])) p = r;
    [M[c], M[p]] = [M[p], M[c]];
    for (let r = 0; r < n; r++) if (r !== c) { const f = cdiv(M[r][c], M[c][c]); for (let k = c; k <= n; k++) M[r][k] = csub(M[r][k], cmul(f, M[c][k])); }
  }
  return M.map((r, i) => cdiv(r[n], r[i]));
}

/** Roots of a polynomial with real coefficients (highest power first), Durand-Kerner iteration. Returns [re, im] pairs. */
export function polyRoots(c) {
  while (c.length > 1 && Math.abs(c[0]) < 1e-300) c = c.slice(1);
  const n = c.length - 1;
  if (n < 1) return [];
  const a = c.map(v => v / c[0]);
  const ev = z => { let r = [1, 0]; for (let i = 1; i <= n; i++) r = cadd(cmul(r, z), [a[i], 0]); return r; };
  let rad = 1 + Math.max(...a.slice(1).map(Math.abs));
  let z = Array.from({ length: n }, (_, k) => [rad * 0.5 * Math.cos(2 * Math.PI * k / n + 0.4), rad * 0.5 * Math.sin(2 * Math.PI * k / n + 0.4)]);
  for (let it = 0; it < 500; it++) {
    let worst = 0;
    for (let i = 0; i < n; i++) {
      let den = [1, 0];
      for (let j = 0; j < n; j++) if (j !== i) den = cmul(den, csub(z[i], z[j]));
      const d = cdiv(ev(z[i]), den);
      z[i] = csub(z[i], d); worst = Math.max(worst, cabs(d));
    }
    if (worst < 1e-14) break;
  }
  return z.map(r => [Math.abs(r[0]) < 1e-12 ? 0 : r[0], Math.abs(r[1]) < 1e-9 ? 0 : r[1]]).sort((p, q) => p[0] - q[0] || p[1] - q[1]);
}

/** Characteristic polynomial coefficients of a real square matrix (Faddeev-LeVerrier), highest power first. */
export function charPoly(A) {
  const n = A.length;
  let M = zeros(n), c = [1];
  for (let k = 1; k <= n; k++) {
    M = add(mul(A, M), scale(eye(n), c[k - 1]));
    c.push(-A.reduce((s, _, i) => s + mul(A, M)[i][i], 0) / k);
  }
  return c;
}
export const eigenvalues = A => polyRoots(charPoly(A));

/** Eigen-decomposition of a real symmetric matrix by Jacobi rotations: { values (ascending), vectors (columns) }. */
export function eigSym(S) {
  const n = S.length;
  let A = S.map(r => r.slice()), V = eye(n);
  for (let sweep = 0; sweep < 60; sweep++) {
    let off = 0;
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) off += A[i][j] ** 2;
    if (off < 1e-30) break;
    for (let p = 0; p < n; p++) for (let q = p + 1; q < n; q++) {
      if (Math.abs(A[p][q]) < 1e-300) continue;
      const th = (A[q][q] - A[p][p]) / (2 * A[p][q]);
      const t = Math.sign(th || 1) / (Math.abs(th) + Math.sqrt(th * th + 1));
      const c = 1 / Math.sqrt(t * t + 1), s = t * c;
      for (let k = 0; k < n; k++) { const x = A[k][p], y = A[k][q]; A[k][p] = c * x - s * y; A[k][q] = s * x + c * y; }
      for (let k = 0; k < n; k++) { const x = A[p][k], y = A[q][k]; A[p][k] = c * x - s * y; A[q][k] = s * x + c * y; }
      for (let k = 0; k < n; k++) { const x = V[k][p], y = V[k][q]; V[k][p] = c * x - s * y; V[k][q] = s * x + c * y; }
    }
  }
  const idx = A.map((_, i) => i).sort((i, j) => A[i][i] - A[j][j]);
  return { values: idx.map(i => A[i][i]), vectors: V.map(r => idx.map(i => r[i])) };
}

// ---------- Lyapunov and Riccati equations
/** Solve A' P + P A + Q = 0 for P (n is small): apply the linear operator P -> A'P + PA to the unit matrices and solve the n^2 system. */
export function lyap(A, Q) {
  const n = A.length, N = n * n, At = T(A), Mat = zeros(N), b = new Array(N);
  for (let c = 0; c < N; c++) {
    const E = zeros(n); E[c % n][Math.floor(c / n)] = 1;
    const R = add(mul(At, E), mul(E, A));
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) Mat[j * n + i][c] = R[i][j];
  }
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) b[j * n + i] = -Q[i][j];
  const x = solve(Mat, b), P = zeros(n);
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) P[i][j] = x[j * n + i];
  return P.map((r, i) => r.map((v, j) => 0.5 * (v + P[j][i])));
}

/** Continuous algebraic Riccati equation  A'P + PA - P B R^-1 B' P + Q = 0  by Newton-Kleinman iteration.
 *  K0 (1 x n) must be stabilising. Returns { P, K, iterations, residual }. */
export function care(A, B, Q, R, K0) {
  const n = A.length;
  let K = K0.map(r => r.slice()), P = null, it = 0;
  const Ri = 1 / R;                              // single input
  for (; it < 60; it++) {
    const Ac = sub(A, mul(B, K));
    const Qb = add(Q, scale(mul(T(K), K), R));
    const Pn = lyap(Ac, Qb);
    const Kn = scale(mul(T(B), Pn), Ri);
    const d = Math.max(...Kn[0].map((v, j) => Math.abs(v - K[0][j])));
    K = Kn; P = Pn;
    if (d < 1e-13) { it++; break; }
  }
  const res = add(add(mul(T(A), P), mul(P, A)), sub(Q, scale(mul(mul(P, B), mul(T(B), P)), Ri)));
  return { P, K, iterations: it, residual: Math.sqrt(res.flat().reduce((s, v) => s + v * v, 0)) };
}

// ---------- the vehicle laboratory model
export const plantMatrices = ({ F_L, G_L, m }) => ({ Ao: [[0, 1], [0, -F_L / m]], Bo: [[0], [-G_L / m]], Co: [[1, 0]] });
export const augmented = ({ F_L, G_L, m }) => ({ A: [[0, 1, 0], [0, -F_L / m, 0], [1, 0, 0]], B: [[0], [-G_L / m], [0]] });

/** Exact PID gains for the target cubic (s + tau0)(s^2 + 2 zeta wn s + wn^2): the mapping used by the code (errata E3). */
export function pidGains({ F_L, G_L, m }, { zeta, wn, tau0 }) {
  return { kD: ((2 * zeta * wn + tau0) * m - F_L) / G_L, kP: ((wn * wn + 2 * zeta * wn * tau0) * m) / G_L, kI: (wn * wn * tau0 * m) / G_L };
}
/** Closed-loop poles of plant + ideal PID: m s^3 + (F + G kD) s^2 + G kP s + G kI = 0. */
export const pidPoles = (p, g) => polyRoots([p.m, p.F_L + p.G_L * g.kD, p.G_L * g.kP, p.G_L * g.kI]);

/** Observer gain L = [l1, l2] so that A - L C has characteristic polynomial s^2 - sum*s + prod, i.e. poles with the given sum and product
 *  (real poles p1, p2: sum = p1 + p2, prod = p1 p2; a complex pair: sum = 2 Re p, prod = |p|^2).  A - L C = [[-l1, 1], [-l2, -a]], a = F_L/m:
 *  s^2 + (l1 + a) s + (a l1 + l2). */
export function observerGain({ F_L, m }, sum, prod) {
  const a = F_L / m, l1 = -sum - a, l2 = prod - a * l1;
  return [l1, l2];
}

/** Controllers as state-space systems u = Cc xc + Dc e,  xc' = Ac xc + Bc e  (same construction as analysis.py). */
export function pidObserverSS(p, g, L) {
  const { Ao, Bo, Co } = plantMatrices(p);
  const Ahat = Ao.map((r, i) => r.map((v, j) => v - L[i] * Co[0][j] + Bo[i][0] * g.kD * (j === 1 ? 1 : 0)));
  const Ac = [[...Ahat[0], Bo[0][0] * g.kI], [...Ahat[1], Bo[1][0] * g.kI], [0, 0, 0]];
  return { Ac, Bc: [L[0] + Bo[0][0] * g.kP, L[1] + Bo[1][0] * g.kP, 1], Cc: [0, g.kD, g.kI], Dc: g.kP };
}
export function lqrObserverSS(p, K, L) {
  const { Ao, Bo, Co } = plantMatrices(p);
  const Ahat = Ao.map((r, i) => r.map((v, j) => v - L[i] * Co[0][j] - Bo[i][0] * K[1] * (j === 1 ? 1 : 0)));
  const Ac = [[...Ahat[0], -Bo[0][0] * K[2]], [...Ahat[1], -Bo[1][0] * K[2]], [0, 0, 0]];
  return { Ac, Bc: [L[0] - Bo[0][0] * K[0], L[1] - Bo[1][0] * K[0], 1], Cc: [0, -K[1], -K[2]], Dc: -K[0] };
}

/** Closed-loop matrix of plant (error coordinates, y = e) with a state-space controller of gain k. */
export function closedLoopMatrix(p, ctl, k = 1) {
  const { Ao, Bo } = plantMatrices(p), nc = ctl.Ac.length;
  const A = zeros(2 + nc);
  for (let i = 0; i < 2; i++) { for (let j = 0; j < 2; j++) A[i][j] = Ao[i][j] + Bo[i][0] * k * ctl.Dc * (j === 0 ? 1 : 0); for (let j = 0; j < nc; j++) A[i][2 + j] = Bo[i][0] * k * ctl.Cc[j]; }
  for (let i = 0; i < nc; i++) { A[2 + i][0] = ctl.Bc[i]; for (let j = 0; j < nc; j++) A[2 + i][2 + j] = ctl.Ac[i][j]; }
  return A;
}

// ---------- frequency responses. Convention (errata E4/E5): P(s) = G/(m s^2 + F s) maps u to -e, C maps e to u, L = P C, negative feedback.
export const plantFR = (p, w) => cdiv([p.G_L, 0], [-p.m * w * w, p.F_L * w]);
export const pidFR = (g, w) => [g.kP, g.kD * w - g.kI / w];
export function ssFR(ctl, w) {
  const n = ctl.Ac.length;
  const M = ctl.Ac.map((r, i) => r.map((v, j) => (i === j ? [-v, w] : [-v, 0])));      // (jwI - Ac)
  const x = csolve(M, ctl.Bc.map(v => [v, 0]));
  let y = [ctl.Dc, 0];
  for (let i = 0; i < n; i++) y = cadd(y, cscale(x[i], ctl.Cc[i]));
  return y;
}
export function gangOfFour(P, C) {
  const L = cmul(P, C), S = cdiv([1, 0], cadd([1, 0], L));
  return { L, S, T: cmul(L, S), PS: cmul(P, S), CS: cmul(C, S) };
}
export const logspace = (a, b, n) => Array.from({ length: n }, (_, i) => 10 ** (a + (b - a) * i / (n - 1)));

/** All gain crossovers |L(jw)| = 1 on a grid (bisection refined) with phase margin (deg, wrapped to (-180, 180]) and delay margin (s). */
export function crossovers(Lfun, ws) {
  const out = [], f = w => cabs(Lfun(w)) - 1;
  for (let i = 0; i < ws.length - 1; i++) if (f(ws[i]) * f(ws[i + 1]) < 0) {
    let lo = ws[i], hi = ws[i + 1];
    for (let k = 0; k < 80; k++) { const mid = Math.sqrt(lo * hi); if (f(lo) * f(mid) <= 0) hi = mid; else lo = mid; }
    const w = Math.sqrt(lo * hi), ph = carg(Lfun(w)) * 180 / Math.PI;
    const pmw = ((ph + 180 + 180) % 360 + 360) % 360 - 180;     // phase margin wrapped to [-180, 180)
    out.push({ w, phase_margin_deg: pmw, delay_margin_s: pmw > 0 ? (pmw * Math.PI / 180) / w : NaN });
  }
  return out;
}
export function peaks(Lfun, ws) {
  let Ms = 0, Mt = 0;
  for (const w of ws) { const L = Lfun(w), S = cdiv([1, 0], cadd([1, 0], L)); Ms = Math.max(Ms, cabs(S)); Mt = Math.max(Mt, cabs(cmul(L, S))); }
  return { Ms, Mt };
}

// ---------- time responses of linear systems (RK4)
/** Simulate x' = A x + Bd d(t) from x0; d is a function of t. Returns { t, x } with x[k] the state at t[k]. */
export function simulateLinear(A, Bd, d, x0, tEnd, dt = 0.01) {
  const n = A.length, f = (t, x) => A.map((r, i) => r.reduce((s, v, j) => s + v * x[j], 0) + Bd[i] * d(t));
  const ts = [0], xs = [x0.slice()];
  let x = x0.slice(), t = 0;
  const N = Math.round(tEnd / dt);
  for (let k = 0; k < N; k++) {
    const k1 = f(t, x), k2 = f(t + dt / 2, x.map((v, i) => v + dt / 2 * k1[i])), k3 = f(t + dt / 2, x.map((v, i) => v + dt / 2 * k2[i])), k4 = f(t + dt, x.map((v, i) => v + dt * k3[i]));
    x = x.map((v, i) => v + dt / 6 * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i])); t += dt;
    ts.push(t); xs.push(x.slice());
  }
  return { t: ts, x: xs };
}

// ---------- nonlinear vehicle force (same formulas as src/acc_lab/vehicle.py)
export function engineGain(v, V) { return V.alpha * V.Tm * (1 - V.beta * (V.alpha * v / V.omega_m - 1) ** 2); }
export function resistance(v, V, m, g) { return m * g * V.Cr * Math.sign(v) + 0.5 * V.rho * V.Cd * V.A_fr * v * Math.abs(v) + m * g * Math.sin(V.theta0); }
export function netForce(v, uTotal, V, m, g, brakeGain) {
  const drive = uTotal >= 0 ? Math.min(uTotal, 1) * engineGain(v, V) : uTotal * brakeGain;
  return drive - resistance(v, V, m, g);
}

/** Linearisation of the force model at speed v (same formulas as VehicleParams.linearise): { u_ref, F_L, G_L }. */
export function linearise(v, V, m, g) {
  const Y = engineGain(v, V);
  const u_ref = (m * g * V.Cr * Math.sign(v) + 0.5 * V.rho * V.Cd * V.A_fr * v * v + m * g * Math.sin(V.theta0)) / Y;
  const X = -2 * V.alpha * V.alpha / V.omega_m * u_ref * V.Tm * V.beta * (V.alpha * v / V.omega_m - 1) - V.rho * V.Cd * V.A_fr * v;
  return { u_ref, F_L: -X, G_L: Y };
}
