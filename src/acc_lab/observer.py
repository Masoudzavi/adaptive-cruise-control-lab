"""SIGN CONVENTION (everywhere in this project): estimation error = TRUE - ESTIMATE, err = x - x_hat; its dynamics are
 err' = (Ao - L Co) err + [0, 1]^T delta(t) with delta = e_ddot + (F_L/m) e_dot + (G_L/m) u (what the model leaves out).
A positive delta pushes err positive. At standstill with the lowest command, delta = (G_L/m) u_min = -5.617 m/s^2, so err_2 -> -3.734 m/s
(the estimate reads +3.734 m/s while the true rate is 0).

Two-state Luenberger observer on [e, e_dot] with measured y = e.

Model: e_ddot = a_A - (F_L/m) e_dot - (G_L/m) u. The observer assumes a_A = 0, so an unknown leader
acceleration biases the estimate (ERRATA E11); with a_A = 0 and the true input u the error obeys
d(err)/dt = (Ao - L Co) err exactly.
"""
from __future__ import annotations

import numpy as np
import scipy.signal as sig


def plant_matrices(F_L: float, G_L: float, m: float):
    Ao = np.array([[0.0, 1.0], [0.0, -F_L / m]])
    Bo = np.array([[0.0], [-G_L / m]])
    Co = np.array([[1.0, 0.0]])
    return Ao, Bo, Co


def observer_gain(Ao, Co, poles) -> np.ndarray:
    """L (2x1) so that eig(Ao - L Co) = poles."""
    res = sig.place_poles(Ao.T, Co.T, np.asarray(poles, dtype=float))
    return res.gain_matrix.T


class Observer:
    def __init__(self, F_L: float, G_L: float, m: float, poles):
        self.Ao, self.Bo, self.Co = plant_matrices(F_L, G_L, m)
        self.L = observer_gain(self.Ao, self.Co, poles)
        self.xhat = np.zeros((2, 1))

    def reset(self, xhat0=(0.0, 0.0)):
        self.xhat = np.array(xhat0, dtype=float).reshape(2, 1)

    def step(self, dt: float, y: float, u_applied: float) -> np.ndarray:
        """Explicit Euler update (as in the source), using the previously applied (saturated) input."""
        innov = y - (self.Co @ self.xhat).item()
        self.xhat = self.xhat + dt * (self.Ao @ self.xhat + self.Bo * u_applied + self.L * innov)
        return self.xhat.ravel()
