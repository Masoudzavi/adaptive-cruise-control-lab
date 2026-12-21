"""Generate crawl metadata for the published, simulation-only ACC Lab."""
import html
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

ORIGIN = "https://masoudzavi.github.io"
BASE = ORIGIN + "/adaptive-cruise-control-lab/"
REPO = "https://github.com/Masoudzavi/adaptive-cruise-control-lab"
AUTHOR = "Masoud Esmaeili"
NAME = "Adaptive Cruise Control Lab"
IMAGE = BASE + "assets/gallery/matched-comparison-light.png"
IMAGE_ALT = "Plots comparing vehicle speed, bumper gap, and distance error in a simulated braking scenario"
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"

DESCRIPTIONS = {
    "index.html": "Explore Masoud Esmaeili’s simulation-only Adaptive Cruise Control Lab: vehicle dynamics, PID, LQR, state estimation, and interactive control experiments.",
    "lessons/index.html": "Follow ten engineering lessons on adaptive cruise control, from vehicle dynamics and PID to optimal control, state estimation, and experimental verification.",
    "labs/index.html": "Try four interactive adaptive cruise control laboratories covering pole placement, LQR, observer design and frequency response.",
    "gallery.html": "Examine reproducible adaptive cruise control figures showing controller comparisons, model assumptions, braking boundaries and verified simulation results.",
    "reference.html": "Find the model, verification methods, reference simulations, frequency analysis, robustness studies and historical replay behind the Adaptive Cruise Control Lab.",
    "method.html": "Read the Adaptive Cruise Control Lab’s modeling assumptions, reproducibility procedure and verification limits for linear and nonlinear simulations.",
    "lab.html": "Compare adaptive cruise control simulations for PID and observer-based LQR, with the model, driving scenario and assumptions shown alongside the results.",
    "frequency.html": "Inspect the simulated control loops’ frequency responses, stability margins and sensitivity functions for the Adaptive Cruise Control Lab.",
    "robustness.html": "Explore adaptive cruise control simulation limits under braking, model mismatch and uncertain parameters, including collision boundaries.",
    "replay.html": "Review the original adaptive cruise control simulations, documented errata, and the distinction between historical and corrected analyses.",
}


def canonical(path):
    if path == "index.html":
        return BASE
    if path.endswith("/index.html"):
        return BASE + path.removesuffix("index.html")
    return BASE + path


def plain(markup):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", "", markup)).split())


def write_metadata(site: Path) -> None:
    pages = sorted(p for p in site.rglob("*.html") if not re.fullmatch(r"google[0-9a-f]{16}\.html", p.name))
    sitemap = ET.Element("urlset", xmlns=NS)
    for page in pages:
        path = page.relative_to(site).as_posix()
        url = canonical(path)
        doc = page.read_text(encoding="utf-8")
        original = re.search(r"<title>(.*?)</title>", doc).group(1)
        title = f"{NAME} | {AUTHOR}" if path == "index.html" else html.unescape(original)
        description = DESCRIPTIONS.get(path)
        if description is None:
            match = re.search(r'<p class="lead">(.*?)</p>', doc, re.S)
            description = plain(match.group(1)).removeprefix("Goal: ") if match else ""
            if not description:
                raise ValueError(f"No meaningful page description: {path}")
            if len(description) > 160:
                description = description[:157].rsplit(" ", 1)[0].rstrip(",;:") + "…"
        E = lambda v: html.escape(v, quote=True)
        tags = [
            f"<title>{E(title)}</title>",
            f'<meta name="description" content="{E(description)}">',
            f'<link rel="canonical" href="{url}">',
            '<meta property="og:type" content="website">',
            f'<meta property="og:site_name" content="{NAME}">',
            f'<meta property="og:title" content="{E(title)}">',
            f'<meta property="og:description" content="{E(description)}">',
            f'<meta property="og:url" content="{url}">',
            f'<meta property="og:image" content="{IMAGE}">',
            f'<meta property="og:image:alt" content="{IMAGE_ALT}">',
            '<meta name="twitter:card" content="summary_large_image">',
            f'<meta name="twitter:title" content="{E(title)}">',
            f'<meta name="twitter:description" content="{E(description)}">',
            f'<meta name="twitter:image" content="{IMAGE}">',
            f'<meta name="twitter:image:alt" content="{IMAGE_ALT}">',
        ]
        if path == "index.html":
            schema = {
                "@context": "https://schema.org",
                "@type": "LearningResource",
                "name": NAME,
                "description": description,
                "url": url,
                "image": IMAGE,
                "author": {"@type": "Person", "name": AUTHOR, "url": "https://github.com/Masoudzavi"},
                "inLanguage": "en",
                "learningResourceType": "Interactive simulation and engineering tutorial",
                "isAccessibleForFree": True,
                "sameAs": REPO,
            }
            tags.append('<script type="application/ld+json">' + json.dumps(schema, ensure_ascii=False) + "</script>")
        doc, count = re.subn(r'<title>.*?</title>\n<meta name="description"[^>]*>(?:\n<link rel="canonical"[^>]*>(?:\n<meta (?:property="og:|name="twitter:)[^>]*>)*(?:\n<script type="application/ld\+json">[^\n]*</script>)?)?', lambda _: "\n".join(tags), doc, count=1)
        if count != 1:
            raise ValueError(f"No page metadata anchor: {path}")
        page.write_text(doc, encoding="utf-8")
        ET.SubElement(ET.SubElement(sitemap, "url"), "loc").text = url
    ET.indent(sitemap)
    ET.ElementTree(sitemap).write(site / "sitemap.xml", encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    write_metadata(Path(__file__).resolve().parents[1] / "site")
