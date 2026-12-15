import pytest

from reference import F_L, G_L, U_REF


def test_linearisation_matches_reference(lin):
    assert lin.u_ref == pytest.approx(U_REF, abs=5e-7)
    assert lin.F_L == pytest.approx(F_L, abs=5e-6)
    assert lin.G_L == pytest.approx(G_L, abs=5e-5)


def test_force_balance_at_operating_point(veh, lin):
    assert veh.force(veh.v_lin, lin.u_ref) == pytest.approx(0.0, abs=1e-8)


def test_slopes_match_finite_differences_of_the_nonlinear_force(veh, lin):
    h = 1e-5
    dFdv = (veh.force(veh.v_lin + h, lin.u_ref) - veh.force(veh.v_lin - h, lin.u_ref)) / (2 * h)
    dFdu = (veh.force(veh.v_lin, lin.u_ref + h) - veh.force(veh.v_lin, lin.u_ref - h)) / (2 * h)
    assert -dFdv == pytest.approx(lin.F_L, rel=1e-6)
    assert dFdu == pytest.approx(lin.G_L, rel=1e-8)


def test_wrong_operating_point_gives_different_slopes(veh, lin):
    # negative case: the check above must be able to fail when the linearisation point is wrong
    other = veh.linearise(30.0)
    assert abs(other.F_L - lin.F_L) > 1.0 and abs(other.G_L - lin.G_L) > 100.0


def test_braking_needs_the_unknown_brake_force(veh):
    with pytest.raises(ValueError, match="brake_gain"):
        veh.force(10.0, -0.5)
