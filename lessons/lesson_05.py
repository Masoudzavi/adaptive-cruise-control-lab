"""Lesson 5: LQR with integral action."""
import numpy as np
from acc_lab import experiments as ex

d = ex.Context.load().design
print("K =", np.round(d.K.ravel(), 4))
p = d.poles
for x in sorted(p, key=lambda z: z.real):
    print(f"pole {x.real:9.5f} {'+' if x.imag >= 0 else '-'} {abs(x.imag):.5f}j" if x.imag else f"pole {x.real:9.5f}")
c = [x for x in p if x.imag > 0][0]
print(f"complex pair: damping ratio {-c.real / abs(c):.3f}")
print(f"CARE residual: absolute {d.care_residual:.1e}, relative {d.care_residual_rel:.1e}")
