"""Lesson 10: replay the original profile as written, and what a test of it looks like."""
from acc_lab import experiments as ex, scenarios as S
from acc_lab.replay import replay_pid

ctx = ex.Context.load()
for as_written in (True, False):
    r = replay_pid(S.pid_standard(as_written), ctx.gains, ctx.lin, ctx.veh.m, 1.2, 0.1)
    print(f"{'as written' if as_written else 'intended  '}: leader min speed {round(float(r.vA.min()), 3) + 0.0:8.3f} m/s, follower min speed {round(float(r.vB.min()), 3) + 0.0:8.3f} m/s")
# a negative case: the test must be able to fail
ok_as_written = abs(replay_pid(S.pid_standard(False), ctx.gains, ctx.lin, ctx.veh.m, 1.2, 0.1).vA.min() - (-39.24)) < 5e-3
print("the intended profile does NOT reproduce the saved leader minimum:", not ok_as_written)
