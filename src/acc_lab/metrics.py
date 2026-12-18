"""Scalar metrics. Definitions follow the source where one exists; every definition is stated."""
from __future__ import annotations

import numpy as np


def iae(t, e) -> float:
    """Integral of |e| dt, trapezoidal rule (source: trapz(t, abs(e)))."""
    return float(np.trapezoid(np.abs(e), t))


def peak_abs(x) -> float:
    return float(np.max(np.abs(x)))


def time_at_saturation(t, saturated) -> float:
    dt = np.diff(t)
    return float(np.sum(dt[np.asarray(saturated)[1:]]))


def time_at_saturation_masked(t, saturated, mask) -> float:
    """Time at an input limit restricted to samples where `mask` is true (e.g. the follower is moving)."""
    dt = np.diff(t)
    return float(np.sum(dt[np.asarray(saturated)[1:] & np.asarray(mask)[1:]]))


def min_speed(v) -> float:
    return float(np.min(v))


def sign_flips(e) -> int:
    return int(np.sum(np.abs(np.diff(np.sign(e))) > 0))


def t63_like(t, e, t_start: float) -> float:
    """Source definition: after the peak of |e| in t >= t_start, time until |e| <= 0.37 * peak. NaN if never."""
    ix = t >= t_start
    if not ix.any():
        return float("nan")
    te, ee = t[ix], np.abs(e[ix])
    i0 = int(np.argmax(ee))
    if ee[i0] <= 1e-6:
        return float("nan")
    j = np.nonzero(ee[i0:] <= 0.37 * ee[i0])[0]
    return float(te[i0 + j[0]] - te[i0]) if j.size else float("nan")


# ---------------------------------------------------------------- P3C: fair-comparison metrics (every definition stated)
def rms(t, e) -> float:
    """Root-mean-square of e over the simulated duration: sqrt( (1/(t_end - t_0)) * integral e^2 dt ). Independent of run length."""
    T = float(t[-1] - t[0])
    return float(np.sqrt(np.trapezoid(np.asarray(e) ** 2, t) / T)) if T > 0 else float("nan")


def min_ttc(gap, vB, vA) -> tuple[float, float]:
    """Minimum time-to-collision TTC = gap / closing_speed, closing_speed = vB - vA.

    Defined only at samples with a positive bumper gap AND a positive closing speed (the follower is approaching). Returns
    (min TTC [s], fraction of samples where TTC is defined); (nan, 0.0) = undefined for the whole run (never closing)."""
    gap, closing = np.asarray(gap), np.asarray(vB) - np.asarray(vA)
    ok = (gap > 0.0) & (closing > 1e-9)
    if not ok.any():
        return float("nan"), 0.0
    return float(np.min(gap[ok] / closing[ok])), float(np.mean(ok))


def min_headway(gap, vB, v_stand: float) -> float:
    """Minimum time headway bumper_gap / v_B over samples where the follower moves faster than v_stand (nan if it never does)."""
    gap, vB = np.asarray(gap), np.asarray(vB)
    ok = vB > v_stand
    return float(np.min(gap[ok] / vB[ok])) if ok.any() else float("nan")


def standstill_error(t, e, vB, v_stand: float, window: float = 5.0) -> float:
    """Signed mean spacing error over the last `window` s IF the follower stood still (v_B <= v_stand) during all of it, else nan.
    A run that ended early (collision) never reaches standstill: nan."""
    tail = np.asarray(t) >= t[-1] - window
    if t[-1] - t[0] < window or not np.all(np.asarray(vB)[tail] <= v_stand):
        return float("nan")
    return float(np.mean(np.asarray(e)[tail]))


def opposite_peak_after_main(t, e, t_start: float) -> float:
    """Overshoot of the disturbance response after t_start: let e_p be the largest-|e| sample after t_start; the overshoot is the
    largest excursion of e on the OTHER side of zero after that sample (0 if e never crosses zero). Units m."""
    ix = np.asarray(t) >= t_start
    if not ix.any():
        return float("nan")
    ee = np.asarray(e)[ix]
    i0 = int(np.argmax(np.abs(ee)))
    sgn = np.sign(ee[i0])
    return float(max(0.0, np.max(-sgn * ee[i0:]))) if sgn != 0 else 0.0


def settling_time(t, e, t_start: float, band: float) -> float:
    """Time from t_start until |e| stays <= band for the rest of the run (0 if already inside; nan if the run ends outside)."""
    t, e = np.asarray(t), np.asarray(e)
    ix = t >= t_start
    if not ix.any():
        return float("nan")
    out = np.abs(e[ix]) > band
    if not out.any():
        return 0.0
    last = int(np.nonzero(out)[0][-1])
    return float(t[ix][last + 1] - t_start) if last + 1 < out.size else float("nan")
