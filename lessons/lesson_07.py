"""Lesson 7: frequency domain, margins, conditional stability."""
import json, pathlib
m = json.loads((pathlib.Path(__file__).resolve().parents[1] / "results" / "margins.json").read_text())
for k, v in m.items():
    print(f"{k:15s} Ms {v['Ms']:.3f}  Mt {v['Mt']:.3f}  k_min {v['gain_margin']:.4f}  PM {v['phase_margin_deg']:.1f} deg  delay margin {v['delay_margin_s']:.3f} s")
print("k_min is a LOWER gain margin: the loops stay stable for every gain above it (no upper limit in the linear model)")
