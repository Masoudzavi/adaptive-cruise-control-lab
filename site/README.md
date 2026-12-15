# Site (local preview)

Static files. Serve the folder with any static server, for example from the repository root:

    .venv\Scripts\python -m http.server 8000 --directory site

then open http://localhost:8000. (Opening the files directly with `file://` blocks the JSON requests in most browsers.)
All data under `site/data/` is generated: `python scripts/p3_export_site_data.py` (about 5 minutes, needs `results/`).
