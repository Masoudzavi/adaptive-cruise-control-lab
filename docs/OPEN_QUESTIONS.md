# Open questions for Masoud (P0)

| ID | Question | Why it matters | Currently |
| --- | --- | --- | --- |
| Q1 | Which gap does the project use as the headline: 15 m (PID code), 100 m (report text) or 180 m (`Delta`, Q2, unused)? | Only the physical clearance and collision claims depend on it; the e-dynamics do not. | Replay uses the value in each script; corrected study value not chosen. |
| Q2 | Is the Word report (25 Feb 2026) the same content as the PDF (10 Sep 2025)? Page numbers in `configs/` cite the PDF. | `source: HW8 report p.n` must point to one fixed file. | PDF treated as reference. |
| Q3 | Wheel radius / brake force limit for the nonlinear extension. Report p.3 gives -760 N·m and an "18-inch diameter" (wheel or rim?), but no gear/final-drive ratio to wheel radius link. | Brake authority and no-reverse handling. | `brake_force_limit: null`. |
| Q4 | Vehicle length and minimum standstill gap for collision detection. | Collision geometry in the nonlinear extension. | `null`. |
| Q5 | Which realistic-speed case do you want in the corrected study (for example leader 20 to 30 m/s)? | Linearisation is valid only near 20 m/s. | Not chosen; will be labelled `assumed` when proposed in P2. |
| Q6 | Repository location and name: created at `Github Profile/adaptive-cruise-control-lab` (not a git remote). OK, or move it? | Branch and pull request need a remote. | Local only; nothing pushed. |
