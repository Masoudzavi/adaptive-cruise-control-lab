# Third-party components

| Component | Version | License | Use | Shipped? |
| --- | --- | --- | --- | --- |
| NumPy, SciPy, python-control, Matplotlib, PyYAML, SymPy | see `pyproject.toml` | BSD-style / MIT | Python core, experiments, figures, derivations | dependencies, not copied |
| pytest | see `pyproject.toml` | MIT | tests | dev only |
| axe-core | 4.14.1 | MPL-2.0 | automated accessibility checks of the site, run by the author during development | **no**: kept in an ignored folder (`.devtools/`), not part of `site/` |

No third-party code is copied into `src/`, `scripts/` or `site/`. The site uses system fonts and no external scripts, fonts or images.
All code in this repository so far was written by Claude (AI); the README contribution section is for the author to write.
| KaTeX | 0.16.11 (npm registry, https://github.com/KaTeX/KaTeX) | MIT | Math typesetting. `tools/vendor/katex/katex.min.js` renders formulas to static HTML+MathML at BUILD time (`scripts/p3d_math.mjs`); `site/assets/vendor/katex/` ships its CSS and woff2 fonts only. No runtime JavaScript, no network. | CSS and fonts shipped; renderer is a build tool |
