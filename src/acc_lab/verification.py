"""P3C independent verification: structure, frequency domain, observer error dynamics, bisection convergence.

Each function returns plain numbers plus pass/fail checks; scripts/p3c_verification.py writes them to results/p3c_verification.json
and tests/test_p3c.py asserts them. Methods differ from the code under test where possible (closed-loop matrices assembled by hand,
crossovers found by grid + root finding instead of control.margin)."""
from __future__ import annotations

import control as ct
import numpy as np
import scipy.linalg as sla
from scipy.optimize import brentq

from . import analysis as an
from . import experiments as ex
from .controllers import augmented_plant
from .observer import observer_gain, plant_matrices


class Ctl:
    """A controller u = C(s) e, either a proper state-space system or the (non-proper) ideal PID kP + kI/s + kD s."""

    def __init__(self, ctx, ss=None, pid=None):
        self.ctx, self.ss, self.pid = ctx, ss, pid

    def freq(self, w):
        if self.pid is not None:
            g = self.pid
            return np.array([g.kP + g.kI / (1j * x) + g.kD * 1j * x for x in w])
        A, B, C, D = (np.asarray(z) for z in (self.ss.A, self.ss.B, self.ss.C, self.ss.D))
        return np.array([(C @ np.linalg.solve(1j * x * np.eye(A.shape[0]) - A, B) + D).item() for x in w])

    def closed_poles(self, k: float = 1.0) -> np.ndarray:
        """Closed-loop eigenvalues of plant + k*C, assembled by hand (state-space) or from the characteristic polynomial (ideal PID)."""
        F, G, m = self.ctx.lin.F_L, self.ctx.lin.G_L, self.ctx.veh.m
        if self.pid is not None:      # 1 + k P C = 0 with P = G/(m s^2 + F s):  m s^3 + (F + k G kD) s^2 + k G kP s + k G kI
            g = self.pid
            return np.roots([m, F + k * G * g.kD, k * G * g.kP, k * G * g.kI]).astype(complex)
        A, B, C = _plant_ss(self.ctx)
        Ac, Bc, Cm, Dc = (np.asarray(z) for z in (self.ss.A, self.ss.B, self.ss.C, self.ss.D))
        Cm, Dc = k * Cm, k * Dc
        return np.linalg.eigvals(np.block([[A + B @ Dc @ C, B @ Cm], [Bc @ C, Ac]]))


def _controllers(ctx: ex.Context):
    lin, m = ctx.lin, ctx.veh.m
    return {"pid_ideal_rate": Ctl(ctx, pid=ctx.gains),
            "pid_obs": Ctl(ctx, ss=an.pid_observer_controller(ctx.gains, lin.F_L, lin.G_L, m, ctx.obs_poles)),
            "lqr_obs": Ctl(ctx, ss=an.lqr_observer_controller(ctx.design, lin.F_L, lin.G_L, m, ctx.obs_poles))}


def _plant_ss(ctx):
    """Plant in the error coordinates with y = e and u positive shrinking e:  e'' = -(F_L/m) e' - (G_L/m) u."""
    A, B, C = plant_matrices(ctx.lin.F_L, ctx.lin.G_L, ctx.veh.m)
    return A, B, C


def loop_response(ctx, Cc: Ctl, w: np.ndarray) -> dict:
    """L, S, T, PS, CS on the frequency grid from the transfer-function formulas (evaluated directly, not via control.feedback).
    Sign convention (analysis.py): P maps u to -e (P = +G_L/(m s^2 + F_L s)), C maps e to u, L = P C, negative feedback."""
    F, G, m = ctx.lin.F_L, ctx.lin.G_L, ctx.veh.m
    s = 1j * np.asarray(w)
    P = G / (m * s**2 + F * s)
    Cf = Cc.freq(w)
    L = P * Cf
    S = 1 / (1 + L)
    return {"P": P, "C": Cf, "L": L, "S": S, "T": L / (1 + L), "PS": P * S, "CS": Cf * S}


def crossovers(w: np.ndarray, L: np.ndarray) -> list[dict]:
    """ALL gain crossovers |L(jw)| = 1 on the grid (refined by root finding) with their phase margins and delay margins."""
    g = np.abs(L) - 1.0
    idx = np.nonzero(np.sign(g[:-1]) * np.sign(g[1:]) < 0)[0]
    return [{"index": int(i)} for i in idx]


def stable_for_gain(ctx, Cc, k: float) -> bool:
    return bool(np.all(Cc.closed_poles(k).real < 0))


def an_cl(ctx, Cc: Ctl):
    """Closed-loop system from python-control (the library cross-check)."""
    P = an.plant_tf(ctx.lin.F_L, ctx.lin.G_L, ctx.veh.m)
    C = an.pid_tf(ctx.gains) if Cc.pid is not None else Cc.ss
    return ct.feedback(P * C, 1)


def frequency_checks(ctx: ex.Context) -> dict:
    out = {}
    w = np.logspace(-4, 4, 40001)
    for name, Cc in _controllers(ctx).items():
        R = loop_response(ctx, Cc, w)
        L = R["L"]
        res = {}
        # identities and closed-loop eigenvalues from two independent constructions
        res["S_plus_T_minus_1_max"] = float(np.max(np.abs(R["S"] + R["T"] - 1)))
        lib = sorted(np.asarray(ct.poles(an_cl(ctx, Cc))).tolist(), key=lambda z: (z.real, z.imag))
        hand = sorted(Cc.closed_poles().tolist(), key=lambda z: (z.real, z.imag))
        res["closed_loop_eigs_hand"] = [[z.real, z.imag] for z in hand]
        res["closed_loop_eigs_vs_control_max_diff"] = float(max(abs(a - b) for a, b in zip(hand, lib)))
        res["all_closed_loop_poles_stable"] = bool(all(z.real < 0 for z in hand))
        # crossovers
        cr = []
        for c in crossovers(w, L):
            i = c["index"]
            f = lambda x: np.abs(loop_response(ctx, Cc, np.array([x]))["L"][0]) - 1.0   # noqa: E731
            wc = brentq(f, w[i], w[i + 1], xtol=1e-12)
            Lc = loop_response(ctx, Cc, np.array([wc]))["L"][0]
            ph = np.degrees(np.angle(Lc))
            pm = (180.0 + ph + 180.0) % 360.0 - 180.0            # phase margin wrapped to (-180, 180]
            cr.append({"w_gc_rad_s": float(wc), "phase_margin_deg": float(pm), "delay_margin_s": float(np.radians(pm) / wc) if pm > 0 else float("nan")})
        res["gain_crossovers"] = cr
        res["n_gain_crossovers"] = len(cr)
        res["delay_margin_s_min_over_crossovers"] = float(np.nanmin([c["delay_margin_s"] for c in cr])) if cr else float("nan")
        # lower gain stability boundary by direct eigenvalue test (not control.margin)
        ks = np.logspace(-3, 3, 241)
        stab = np.array([stable_for_gain(ctx, Cc, k) for k in ks])
        first_stable = int(np.argmax(stab)) if stab.any() else None
        res["stable_for_all_k_from_grid"] = bool(first_stable is not None and stab[first_stable:].all())
        if first_stable:
            lo, hi = ks[first_stable - 1], ks[first_stable]
            for _ in range(60):
                mid = np.sqrt(lo * hi)
                lo, hi = (lo, mid) if stable_for_gain(ctx, Cc, mid) else (mid, hi)
            res["k_min_stability_boundary"] = float(hi)
        res["k_checked_range"] = [float(ks[0]), float(ks[-1])]
        out[name] = res
    return out


def structure_checks(ctx: ex.Context) -> dict:
    d = ctx.design
    A, B = augmented_plant(ctx.lin.F_L, ctx.lin.G_L, ctx.veh.m)
    ctrb = np.hstack([B, A @ B, A @ A @ B])
    Ao, Bo, Co = plant_matrices(ctx.lin.F_L, ctx.lin.G_L, ctx.veh.m)
    obsv = np.vstack([Co, Co @ Ao])
    Acl = d.A - d.B @ d.K
    lyap = Acl.T @ d.P + d.P @ Acl + d.Q + d.K.T @ d.R @ d.K              # A_cl' P + P A_cl + Q + K' R K = 0
    rng = np.random.default_rng(0)
    xs = rng.normal(size=(50, 3))
    vdot = np.array([2 * x @ d.P @ Acl @ x for x in xs])
    vdot_formula = np.array([-x @ (d.Q + d.K.T @ d.R @ d.K) @ x for x in xs])
    Lo = observer_gain(Ao, Co, ctx.obs_poles)
    care = d.A.T @ d.P + d.P @ d.A - d.P @ d.B @ np.linalg.solve(d.R, d.B.T @ d.P) + d.Q
    return {
        "controllability_rank_augmented": int(np.linalg.matrix_rank(ctrb)), "observability_rank_observer": int(np.linalg.matrix_rank(obsv)),
        "care_residual_frobenius": float(np.linalg.norm(care)), "care_residual_relative_to_Q": float(np.linalg.norm(care) / np.linalg.norm(d.Q)),
        "lyapunov_identity_residual": float(np.linalg.norm(lyap)),
        "vdot_formula_max_abs_diff": float(np.max(np.abs(vdot - vdot_formula))),
        "P_symmetric_positive_definite": bool(np.allclose(d.P, d.P.T) and np.all(np.linalg.eigvalsh(d.P) > 0)),
        "K": d.K.ravel().tolist(), "K_equals_Rinv_BtP": bool(np.allclose(d.K, np.linalg.solve(d.R, d.B.T @ d.P))),
        "lqr_poles": [[z.real, z.imag] for z in d.poles], "observer_poles_requested": list(map(float, ctx.obs_poles)),
        "observer_poles_achieved": sorted(np.linalg.eigvals(Ao - Lo @ Co).real.tolist()), "observer_gain": Lo.ravel().tolist(),
    }


# ----------------------------------------------------------------------------- observer error dynamics (4.3)
def observer_error_analysis(ctx: ex.Context) -> dict:
    """Derivation check. With err = x - x_hat (x = [e, e_dot]) and the observer fed the commanded increment u:
         err' = (Ao - L Co) err + [0, 1]^T delta(t),   delta = e_ddot_true + (F_L/m) e_dot_true + (G_L/m) u
    delta is everything the observer model leaves out: unknown leader acceleration, the leader-speed term of the full
    linearisation, plant nonlinearity, and the mismatch between the commanded input and the force the plant really produces.
    At standstill (e_ddot = e_dot = 0) with the command held at u: delta = (G_L/m) u and the steady-state error is
         err_ss = (A_err)^-1 (-[0,1] delta) -> err2_ss = l1 delta / (l2 + (F_L/m) l1)."""
    from .site_data import run_case
    F, G, m = ctx.lin.F_L, ctx.lin.G_L, ctx.veh.m
    Ao, Bo, Co = plant_matrices(F, G, m)
    Lo = observer_gain(Ao, Co, ctx.obs_poles)
    Aerr = Ao - Lo @ Co
    l1, l2 = Lo.ravel()
    u_lo = ctx.u_lim[0]
    delta_ss = G / m * u_lo
    err_ss = np.linalg.solve(Aerr, -np.array([[0.0], [1.0]]) * delta_ss).ravel()
    out = {"l1": float(l1), "l2": float(l2), "delta_standstill_mps2": float(delta_ss), "err_ss_formula": err_ss.tolist(),
           "standstill_bias_formula_mps": float(abs(err_ss[1])), "windows": []}
    # replay on the nonlinear realistic stop: measured estimate error vs error propagated from delta(t) = measured quantities
    from .site_data import OBS_WINDOWS, observer_estimate
    for c in ("pid_obs", "lqr_obs"):
        res, _ = run_case(ctx, "nonlinear", "realistic_stop", "gap15", c, T_end=ctx.rb("horizon"))
        est = observer_estimate(ctx, res)
        err_meas = res.edot - est
        aA = np.gradient(res.vA, res.t)
        aB = res.extras["aB"]
        edd = aA - aB                                            # true e_ddot
        u_prev = np.concatenate([[0.0], res.u[:-1]])             # the observer is fed the previous applied input
        delta = edd + (F / m) * res.edot + (G / m) * u_prev
        delta_lead = aA + (F / m) * (res.vA - ctx.veh.v_lin) * 0.0   # contribution (1): unknown leader acceleration alone
        delta_vlin = (F / m) * (res.vA - ctx.veh.v_lin)          # contribution (2): omitted leader-speed term of the full linearisation
        rest = delta - aA - delta_vlin                           # (3): nonlinearity and command-vs-realised-force mismatch (standstill)
        def propagate(d):
            x = np.zeros(2); y = np.zeros(len(res.t))
            for k in range(1, len(res.t)):
                x = x + res.dt * (Aerr @ x + np.array([0.0, d[k - 1]]))
                y[k] = x[1]
            return y
        parts = {"unknown_leader_acceleration": propagate(aA), "omitted_leader_speed_term": propagate(delta_vlin), "nonlinearity_and_command_mismatch": propagate(rest)}
        total = sum(parts.values())
        for name, a, b in OBS_WINDOWS:
            w = (res.t >= a) & (res.t < b)
            out["windows"].append({"controller": c, "window": name, "t0": a, "t1": b, "max_abs_measured_error_mps": float(np.abs(err_meas[w]).max()),
                                   "max_abs_error_from_delta_mps": float(np.abs(total[w]).max()),
                                   **{f"max_abs_{k}_mps": float(np.abs(v[w]).max()) for k, v in parts.items()},
                                   "max_abs_delta_mps2": float(np.abs(delta[w]).max())})
    return out


# ----------------------------------------------------------------------------- collision boundary (4.4)
def bisection_convergence(ctx: ex.Context, dts=(0.02, 0.01, 0.005), tol=5e-4) -> dict:
    """Brake-gain collision threshold (realistic stop, 15 m, nonlinear) at several integration steps, plus a local scan."""
    from .site_data import run_case
    out = {"tolerance": tol, "dts": list(dts), "per_dt": {}}
    for dt in dts:
        row = {}
        for c in ex.MATCHED:
            lo, hi = 0.0, 1.0
            while hi - lo > tol:
                mid = 0.5 * (lo + hi)
                col = run_case(ctx, "nonlinear", "realistic_stop", "gap15", c, brake_scale=mid, T_end=ctx.rb("horizon"), dt=dt)[1]["collision"]
                lo, hi = (mid, hi) if col else (lo, mid)
            row[c] = {"collides_up_to": lo, "no_collision_from": hi}
        out["per_dt"][str(dt)] = row
    return out


def local_scan(ctx: ex.Context, lo=0.5, hi=0.65, n=16) -> dict:
    """Collision flag and minimum bumper gap on a grid of brake scales around the transition (local, scenario-specific)."""
    from .site_data import run_case
    grid = np.linspace(lo, hi, n)
    out = {"grid": [round(float(x), 4) for x in grid], "per_controller": {}}
    for c in ex.MATCHED:
        flags, gaps = [], []
        for k in grid:
            m = run_case(ctx, "nonlinear", "realistic_stop", "gap15", c, brake_scale=float(k), T_end=ctx.rb("horizon"))[1]
            flags.append(bool(m["collision"])); gaps.append(round(float(m["min_bumper_gap_m"]), 4))
        flips = int(np.sum(np.abs(np.diff(np.array(flags, dtype=int)))))
        out["per_controller"][c] = {"collision": flags, "min_bumper_gap_m": gaps, "n_transitions_on_grid": flips}
    return out
