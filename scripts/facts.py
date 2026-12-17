"""Counts used in prose (site, README, lessons). Counted from the files themselves so no count is ever typed by hand."""
from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]


def counts() -> dict:
    lessons = sorted((ROOT / "lessons_src").glob("lesson_*.html"))
    layers = len(re.findall(r'<section class="layer"', lessons[0].read_text(encoding="utf8")))
    js = (ROOT / "site/assets/js/lessonpage.js").read_text(encoding="utf8")
    body = js[js.index("const DEMOS = {"):]
    body = body[: body.index("};")]
    demos = len(re.findall(r"^\s*([a-z]\w*)\s*[:(]", body, re.M)) or len(re.findall(r"\b([a-z]+):\s*\(?\w*\)?\s*=>", body))
    labs = len(list((ROOT / "site/labs").glob("*.html"))) - 1 if (ROOT / "site/labs").exists() else 0
    figs = json.loads((ROOT / "site/data/figures.json").read_text(encoding="utf8")) if (ROOT / "site/data/figures.json").exists() else []
    import p3e_diagrams as dg
    return {"lessons": len(lessons), "layers": layers, "demos": demos, "labs": labs, "figures": len(figs), "diagrams": len(dg.DIAGRAMS)}


def vehicle_length() -> float:
    """The assumed vehicle length (configs/scenarios.yaml) as exported to site/data/runs/index.json."""
    return json.loads((ROOT / "site/data/runs/index.json").read_text(encoding="utf8"))["vehicle_length_m"]


def stamp_vehicle_length() -> int:
    """Write the generated constants into every page: data-len on #gap-def and a JSON block that the page scripts read (so no script types them)."""
    const = (ROOT / "site/data/constants.json").read_text(encoding="utf8").strip()
    block = f'<script type="application/json" id="constants">{json.dumps(json.loads(const), separators=(",", ":"))}</script>'
    n = 0
    for p in (ROOT / "site").rglob("*.html"):
        t = p.read_text(encoding="utf8"); o = t
        if 'id="gap-def"' in t and 'id="gap-def" data-len=' not in t:
            t = t.replace('id="gap-def"', f'id="gap-def" data-len="{vehicle_length():g}"')
        if 'id="constants"' not in t and "</body>" in t:
            t = t.replace("</body>", block + "\n</body>", 1)
        if t != o:
            p.write_text(t, encoding="utf8"); n += 1
    return n
