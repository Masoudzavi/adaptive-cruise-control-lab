# Reproducing the results

Everything on the site and in the README is generated from the configuration files by the scripts below. Nothing is copied by hand.

## Environment

- Python 3.11 or 3.12. Exact package versions are in `requirements.lock` (Python 3.12, the environment that generated the published results) and `requirements-py311.lock` (Python 3.11, which cannot install the newest NumPy and SciPy). CI installs the matching file on Windows and Ubuntu.
- Node.js: the major version in `.nvmrc`. It is needed for the formula typesetting at build time and for the JavaScript-versus-Python numerical comparison. A missing Node.js makes the corresponding test fail; it is never skipped silently.
- Chrome or Edge (Chromium) for the browser checks only. They are run locally, not in CI.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.lock      # on Python 3.11 use requirements-py311.lock
.venv\Scripts\python -m pip install --no-deps -e .
```

## Verification

```powershell
.venv\Scripts\python -m pytest            # Python tests (passed, failed and skipped are reported separately)
node tests/js/check_numeric.mjs            # JavaScript numerics against the Python values
node tests/browser/check_interactions.mjs light   # browser interaction checks (needs Chrome or Edge); also: dark
```

## Generation, in order

Run from a clean, committed source tree so that the manifests record a clean state.

1. `scripts/p2_run.py`: experiment matrix and `results/manifest.json`.
2. `scripts/p3c_verification.py`: mathematical verification (`results/p3c_verification.json`, `docs/generated/hw8_requirements.md`).
3. `scripts/p3_export_site_data.py`: data for the site (`site/data/`).
4. `scripts/p1_gates.py` and `scripts/p2_summary.py`: replay gates and the results summary.
5. `scripts/p3e_figures.py`: the scientific figures (byte-reproducible with the locked versions).
6. `scripts/p3_build_site.py`: lesson pages, laboratories, homepage and gallery.
7. `scripts/p3e_readme.py`: the README and its animations.

## Generated-artifact policy

The generated files are committed after the source commit that produced them. The manifests record the source commit SHA, the configuration hashes, the package versions and whether the working tree was dirty (it must not be); they cannot name the commit that contains them, and they do not try to. `tests/test_p3g.py` checks the clean flag and the configuration hashes.

## Local preview

Serving over HTTP is the reliable way to open the site, because some browsers restrict scripts on `file://` pages:

```powershell
.venv\Scripts\python -m http.server 8000 --directory site
```

Then open `http://localhost:8000/`.
