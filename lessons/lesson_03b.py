"""Lesson 3 (check): does the PID design meet 'no overshoot' and 'time constant' for a constant leader acceleration?"""
from acc_lab import experiments as ex, verification as v

r = v.requirements_assessment(ex.Context.load())
print(f"target time constant {r['tau_target_s']} s, tolerance {r['tau_tolerance_rel'] * 100:.0f} %")
for name, c in r["controllers"].items():
    a = c["a_plus_g_over_3"]
    print(f"{name:15s} overshoot {a['opposite_excursion_fraction'] * 100:5.2f} % of the peak: {a['R1_no_overshoot']:7s}"
          f" | slowest pole tau {c['slowest_pole_time_constant_s']:.3f} s: {a['R2a_dominant_pole_time_constant']:7s}"
          f" | peak-to-37% {a['t63_after_peak_s']:.2f} s: {a['R2b_t63_after_peak']}")
