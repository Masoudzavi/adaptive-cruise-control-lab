import numpy as np
import pytest
import scipy.linalg as sla

from acc_lab.observer import Observer, observer_gain, plant_matrices
from conftest import Q2_FL, Q2_GL
from reference import OBS_L


def _obs(veh):
    return Observer(Q2_FL, Q2_GL, veh.m, [-2.0, -6.0])


def test_observer_gain_and_poles(veh):
    Ao, _, Co = plant_matrices(Q2_FL, Q2_GL, veh.m)
    L = observer_gain(Ao, Co, [-2.0, -6.0])
    assert L.ravel() == pytest.approx(OBS_L, abs=5e-6)
    assert np.sort(np.linalg.eigvals(Ao - L @ Co).real) == pytest.approx([-6.0, -2.0], abs=1e-9)


def _run(veh, a_leader, T=6.0, dt=1e-4):
    """True plant error state vs observer with the same (known) input u(t); returns time, err = x - xhat."""
    obs = _obs(veh)
    Ao, Bo, _ = plant_matrices(Q2_FL, Q2_GL, veh.m)
    x = np.array([[0.7], [-0.4]])          # true state, different from the observer's zero start
    n = int(T / dt)
    err = np.zeros((n, 2))
    u = 0.0
    for k in range(n):
        t = k * dt
        u_next = 0.3 * np.sin(1.3 * t)      # known, arbitrary input
        y = x[0, 0]                          # measurement taken before the plant advances (same order as the source)
        xh = obs.step(dt, y, u)
        x = x + dt * (Ao @ x + Bo * u + np.array([[0.0], [a_leader]]))
        err[k] = x.ravel() - obs.xhat.ravel()
        u = u_next
    return err, obs


def test_estimation_error_decays_at_the_designed_rate_with_known_input_and_no_leader_acceleration(veh):
    err, obs = _run(veh, a_leader=0.0)
    Acl = obs.Ao - obs.L @ obs.Co
    # error obeys err' = (Ao - L Co) err: compare with the exact matrix exponential at t = 3 s
    k3 = int(3.0 / 1e-4)
    e0 = err[0]
    predicted = sla.expm(Acl * (k3 * 1e-4)) @ e0
    assert err[k3] == pytest.approx(predicted, abs=2e-3)
    assert np.linalg.norm(err[-1]) < 1e-4


def test_unmodelled_leader_acceleration_biases_the_estimate(veh):
    # negative case (ERRATA E11): with a_A != 0 the error does NOT go to zero; bias = -(Ao-LCo)^-1 [0; a]
    a = 1.0
    err, obs = _run(veh, a_leader=a, T=8.0)
    Acl = obs.Ao - obs.L @ obs.Co
    bias = -np.linalg.solve(Acl, np.array([0.0, a]))
    assert np.linalg.norm(err[-1]) > 0.1
    assert err[-1] == pytest.approx(bias, abs=1e-2)
