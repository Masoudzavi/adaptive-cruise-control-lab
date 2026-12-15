import pytest

from acc_lab.controllers import lqr_design_from_config, pid_gains_from_config
from acc_lab.vehicle import VehicleParams


@pytest.fixture(scope="session")
def veh():
    return VehicleParams.from_config()


@pytest.fixture(scope="session")
def lin(veh):
    return veh.linearise()


@pytest.fixture(scope="session")
def gains(lin, veh):
    return pid_gains_from_config(lin, veh.m)


# The Q2 script hard-codes the rounded F_L, G_L (CMS HW8 Q2.mlx:7-8); the Q2 replay must use them.
Q2_FL, Q2_GL = 22.7087, 4681.0658


@pytest.fixture(scope="session")
def lqr_q2(veh):
    return lqr_design_from_config(Q2_FL, Q2_GL, veh.m)
