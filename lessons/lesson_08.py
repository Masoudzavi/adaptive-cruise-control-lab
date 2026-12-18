"""Lesson 8: a fair comparison."""
import csv, pathlib
rows = [r for r in csv.DictReader(open(pathlib.Path(__file__).resolve().parents[1] / "results" / "matrix_summary.csv"))
        if r["plant"] == "nonlinear" and r["scenario"] == "realistic_stop" and r["gap"] == "gap15"]
print("same plant, same input limits [-1.2, 1.0], same leader profile, same step, same observer poles:")
for r in rows:
    print(f"{r['controller']:10s} min bumper gap {float(r['min_bumper_gap_m']):5.2f} m   max |e| {float(r['max_abs_e_m']):5.2f} m   IAE {float(r['iae_m_s']):6.1f}")
