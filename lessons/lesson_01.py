"""Lesson 1: spacing, bumper gap and the error variable e."""
from acc_lab import experiments as ex

ctx = ex.Context.load()
L = ctx.vehicle_length
for name, spacing in ctx.gaps.items():
    print(f"desired spacing {spacing:5.1f} m (front bumper to front bumper)  ->  desired bumper gap {spacing - L:5.1f} m")
# e = spacing - desired spacing: positive means farther than desired
for spacing_now in (20.0, 15.0, 10.0):
    print(f"measured spacing {spacing_now:4.1f} m, desired 15 m -> e = {spacing_now - 15.0:+.1f} m")
