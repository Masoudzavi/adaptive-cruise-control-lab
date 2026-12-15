# Private sources inventory (P0)

The originals live in `private_sources/` (git-ignored, never published). This file records only aliases,
sizes and SHA-256 hashes, so a later phase can prove which files were used. The real file names contain a
student ID and are deliberately not recorded here.

| Alias | Kind | Bytes | SHA-256 |
| --- | --- | ---: | --- |
| `src_pid.mlx` | MATLAB live script, PID (243 code lines) | 368781 | `357151791c6012506119d6a60734169d8d0d3ba8173216550ed87bec4bc6a0dd` |
| `src_q2.mlx` | MATLAB live script, LQR + observer (283 code lines incl. final) | 245938 | `fe5dc152017f1df3eeed9d5b324839a43fea0fe668f2600be7dbb31fc5dfdfd3` |
| `src_report.docx` | Report, Word (modified 25 Feb 2026) | 1225970 | `440c9df1dfe74e20894d66a7c3a06e9bbc47c86d0f1f1c7e78cebe0333fa1d43` |
| `src_report.pdf` | Report, PDF (10 Sep 2025, 32 pages); **report page numbers in `configs/` refer to this file** | 1286270 | `5d595fa7baf248f0360e8e0c1e0c8397f86e639d5001e7e12ed70b32b4c207da` |
| `src_pid.m` (extracted) | code text of `src_pid.mlx` (CDATA of `matlab/document.xml`) | 10411 | `7bd18fb0f64f3989807148f990fc6ca30f37d615ad15cb440a6191bd7b42cd51` |
| `src_q2.m` (extracted) | code text of `src_q2.mlx` | 10868 | `f37fab8526af4317c8ef5f55f7c2607cb4fd1c856baa5332835eac673af16b2e` |

Line numbers in `source:` fields count lines of the extracted code text (1-based).

Not copied, seen in the source folder: a second report PDF (25 Feb 2026), a PDF of an Astrom book excerpt and two
figure JPGs from that book (third-party material, not to be redistributed), and temporary Word files.

Confirmed locally: `.gitignore` excludes `private_sources/`; no file under `private_sources/` is referenced by
any config or script (scripts read only `configs/`).
