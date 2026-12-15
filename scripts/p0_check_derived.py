"""P0 independent check of the derived quantities listed in CLAUDE.md.

Reads only configs/*.yaml (never private_sources/). Prints measured values and
PASS/FAIL against the reference values from the HW8 printouts. A failure is a
result: nothing here tunes a parameter to make it pass.

Run:  .venv/Scripts/python scripts/p0_check_derived.py
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import scipy.linalg as sla
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name):
    with open(ROOT / "configs" / name, encoding="utf8") as fh:
        return yaml.safe_load(fh)


def val(d, key):
    v = d[key]["value"]
    if v is None:
        raise SystemExit(f"parameter {key} is null; cannot run check")
    return v


def main() -> int:
    veh, ctl, scn = load("vehicle.yaml"), load("controllers.yaml"), load("scenarios.yaml")
    p = veh["parameters"]
    m, g, Cr, rho, Cd, Afr = (val(p, k) for k in ("mass", "g", "Cr", "rho", "Cd", "A_fr"))
    Tm, wm, beta = val(p, "Tm"), val(p, "omega_m"), val(p, "beta")
    alpha = val(p, "gear_ratios")[val(p, "gear_index") - 1]
    v = val(p, "v_lin")

    Y = alpha * Tm * (1 - beta * (alpha * v / wm - 1) ** 2)
    u_ref = (m * g * Cr + 0.5 * rho * Cd * Afr * v**2) / Y
    X = -2 * alpha**2 / wm * u_ref * Tm * beta * (alpha / wm * v - 1) - rho * Cd * Afr * v
    FL, GL = -X, Y
    # G_L as derived from the unrounded engine map; Q2 script hardcodes rounded 4681.0658
    G_L_Q2, F_L_Q2 = 4681.0658, 22.7087

    c = ctl["pid"]
    zeta, wn, tau0 = val(c, "zeta"), val(c, "wn"), val(c, "tau0")
    kD = ((2 * zeta * wn + tau0) * m - FL) / GL
    kP = ((wn**2 + 2 * zeta * wn * tau0) * m) / GL
    kI = (wn**2 * tau0 * m) / GL
    poles_pid = np.roots([1, (FL + GL * kD) / m, GL * kP / m, GL * kI / m])

    q = ctl["lqr"]
    Q = val(q, "alpha_scale") * np.diag(val(q, "Q_ratio"))
    R = np.array([[val(q, "R")]])
    A = np.array([[0, 1, 0], [0, -F_L_Q2 / m, 0], [1, 0, 0]])
    B = np.array([[0], [-G_L_Q2 / m], [0]])
    P = sla.solve_continuous_are(A, B, Q, R)
    K = (np.linalg.solve(R, B.T @ P)).ravel()
    care_res = np.linalg.norm(A.T @ P + P @ A - P @ B @ np.linalg.solve(R, B.T @ P) + Q)
    Acl = A - B @ K[None, :]
    poles_lqr = np.linalg.eigvals(Acl)
    Qbar = Q + K[:, None] * R * K[None, :]
    lamP, lamQb = np.linalg.eigvalsh(P), np.linalg.eigvalsh(Qbar)
    sigma = np.sqrt(lamP.max() / lamP.min())
    tau_bound = 2 * lamP.max() / lamQb.min()

    # Observer: place poles -2,-6 on (Ao, Co)  =>  L from the characteristic polynomial
    a22 = -F_L_Q2 / m
    o = ctl["observer"]
    p1, p2 = val(o, "poles")
    # char poly of Ao-L*Co: s^2 + (l1 - a22) s + (l2 - a22*l1), matched to (s-p1)(s-p2)
    l1 = -(p1 + p2) + a22
    l2 = p1 * p2 + a22 * l1

    # Leader profile as written in CMS HW8.mlx:40-42 (overlapping masks)
    sc = scn["pid_standard"]
    t_acc, a_acc = val(sc, "t_acc"), val(sc, "a_acc")
    t_cr, a_dec = val(sc, "t_cruise"), val(sc, "a_dec")
    t_dec = a_acc * t_acc / -a_dec
    tt = np.linspace(0, t_acc + t_cr + t_dec + 5, 400001)
    a = (tt < t_acc) * a_acc + ((tt >= t_acc) & (tt < t_acc + t_cr + t_dec)) * a_dec
    vA = np.concatenate([[0], np.cumsum((a[1:] + a[:-1]) / 2 * np.diff(tt))])
    a_intended = (tt < t_acc) * a_acc + ((tt >= t_acc + t_cr) & (tt < t_acc + t_cr + t_dec)) * a_dec
    vA_int = np.concatenate([[0], np.cumsum((a_intended[1:] + a_intended[:-1]) / 2 * np.diff(tt))])

    rows = []

    def chk(name, got, ref, tol):
        got_a, ref_a = np.atleast_1d(got), np.atleast_1d(ref)
        err = float(np.max(np.abs(got_a - ref_a)))
        rows.append((name, got_a, ref_a, err, err <= tol))

    chk("u_ref", u_ref, 0.0636137, 5e-7)
    chk("F_L", FL, 22.7087271, 5e-6)
    chk("G_L", GL, 4681.06576, 5e-5)
    chk("kP", kP, 0.44434326, 5e-7)
    chk("kI", kI, 0.06836050, 5e-7)
    chk("kD", kD, 0.62748345, 5e-7)
    chk("PID poles", np.sort(poles_pid.real), np.sort([-2, -0.74533, -0.21467]), 2e-5)
    chk("LQR K", K, [-2.778756, -5.755987, -0.653197], 5e-6)
    chk("LQR poles (real)", np.sort(poles_lqr.real), np.sort([-26.48, -0.24343, -0.24343]), 6e-3)
    chk("LQR poles |imag|", np.sort(np.abs(poles_lqr.imag)), np.sort([0, 0.23709, 0.23709]), 6e-5)
    chk("sigma", sigma, 4.3974, 5e-4)
    chk("tau_bound", tau_bound, 81.362, 5e-3)
    chk("observer L", [l1, l2], [7.97729, 11.81885], 5e-6)
    chk("leader min speed as written", vA.min(), -39.24, 5e-3)
    chk("leader peak speed (std)", vA.max(), 32.7, 5e-3)
    chk("intended-profile final speed", vA_int[-1], 0.0, 5e-3)

    print(f"CARE residual (Frobenius): {care_res:.3e}  (reference ~8e-13)")
    ok = care_res < 1e-9
    print(f"{'PASS' if ok else 'FAIL'} CARE residual < 1e-9")
    for name, got, ref, err, passed in rows:
        print(f"{'PASS' if passed else 'FAIL'} {name:28s} max|err|={err:.2e} got={np.round(got, 6)} ref={ref}")
        ok &= passed
    print("ALL PASS" if ok else "SOME FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
