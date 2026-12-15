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
