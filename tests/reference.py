"""Reference values. Origin: saved printouts of the HW8 scripts and CLAUDE.md 'Verified facts' (independently
reproduced 15 Dec 2026). They are targets for tests, never inputs to the model."""
U_REF, F_L, G_L = 0.0636137, 22.7087271, 4681.06576
KP, KI, KD = 0.44434326, 0.06836050, 0.62748345
PID_POLES = (-2.0, -0.74533, -0.21467)
LQR_K = (-2.778756, -5.755987, -0.653197)
LQR_REAL_POLE, LQR_PAIR = -26.48, (-0.24343, 0.23709)
SIGMA, TAU_BOUND = 4.3974, 81.362
OBS_L = (7.97729, 11.81885)
PID_STD_IAE, PID_STD_PEAK_U = 31.56, 0.9044     # as PRINTED by the saved MATLAB output (2 and 4 decimals): compare our value rounded to the same digits
PID_STD_VA_MIN, PID_STD_VB_MIN = -39.24, -40.07
PID_STOP_VB_MIN = -1.2502
LEADER_PEAKS = {"pid_standard": 32.7, "pid_rolling": 81.75, "pid_stop": 81.75, "q2_stop": 81.75, "q2_rolling": 101.75}
Q2_STOP_MAXE, Q2_STOP_VB_MIN = 4.946, -2.1381    # saved MATLAB prints 3 decimals
Q2_ROLLING_SAT_TIME = 2.57
GOF_RHP_PID, GOF_RHP_Q2 = 3.5296, 1.8631
