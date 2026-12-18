# Third-party components

Every third-party file or package that is copied into, shipped with, or used to build this repository is listed here.
Exact Python versions are in `requirements.lock`. Nothing from `private_sources/` is listed because nothing from it is published.

| File or package | Version | Licence | What it is used for | Changes |
| --- | --- | --- | --- | --- |
| `site/assets/vendor/katex/katex.min.css` | KaTeX 0.16.11 | MIT (`site/assets/vendor/katex/LICENSE`) | Styling of the formulas that are typeset at build time | none |
| `site/assets/vendor/katex/fonts/KaTeX_*.woff2` (the KaTeX font files) | KaTeX 0.16.11 | SIL Open Font License 1.1, Design Science and Khan Academy (`site/assets/vendor/katex/fonts/OFL-1.1.txt`) | Fonts for the typeset formulas, served from the site (no network) | none |
| `tools/vendor/katex/katex.min.js` | KaTeX 0.16.11 | MIT (`tools/vendor/katex/LICENSE`) | Build tool: `scripts/p3d_math.mjs` renders formulas to static HTML and MathML; not shipped in `site/` | none |
| NumPy, SciPy, python-control, Matplotlib, PyYAML, SymPy | pinned in `requirements.lock` | BSD-style / MIT | The Python core, the experiments and the figures | dependencies, not copied |
| Matplotlib's bundled DejaVu Sans | with Matplotlib | Bitstream Vera / public-domain-style licence of DejaVu | Glyphs inside the PNG figures (the SVG figures keep text as text) | none |
| Pillow | 13.0.0 | MIT-CMU (HPND-style) | Build tool: assembles the README animations (`scripts/p3e_readme.py`); not shipped | dependency, not copied |
| pytest | pinned in `requirements.lock` | MIT | Tests | dev only |
| axe-core | 4.14.1 | MPL-2.0 | Automated accessibility checks run during development | not part of the repository (ignored folder `.devtools/`) |

The site loads no external scripts, fonts or images and uses system fonts for the interface.

Code in this repository was written with AI assistance (Claude Code); the README contribution section is written by the author.

`tests/test_p3g.py` fails if a file under `site/assets/vendor/` or `tools/vendor/` is not covered by a row above.
