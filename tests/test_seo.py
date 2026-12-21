"""Public Pages metadata and sitemap stay consistent after regeneration."""
import json
from html.parser import HTMLParser
from pathlib import Path
import re
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
BASE = "https://masoudzavi.github.io/adaptive-cruise-control-lab/"


class HTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self.in_title = False
        self.meta = {}
        self.canonicals = []
        self.h1 = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "title":
            self.in_title = True
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs["href"])
        if tag == "meta" and ("name" in attrs or "property" in attrs):
            self.meta[attrs.get("name", attrs.get("property"))] = attrs.get("content")
        if tag == "h1":
            self.h1 += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data


def test_canonical_graph_and_sitemap():
    targets = set()
    titles, descriptions = set(), set()
    for path in SITE.rglob("*.html"):
        if re.fullmatch(r"google[0-9a-f]{16}\.html", path.name):
            continue
        rel = path.relative_to(SITE).as_posix()
        canonical = BASE + (rel.removesuffix("index.html") if path.name == "index.html" else rel)
        page = HTML()
        source = path.read_text(encoding="utf-8")
        page.feed(source)
        assert page.h1 == 1, rel
        assert page.canonicals == [canonical], rel
        assert page.title and page.title not in titles, rel
        desc = page.meta["description"]
        assert desc and desc not in descriptions, (rel, desc)
        assert "noindex" not in page.meta.get("robots", "").lower()
        assert page.meta["og:url"] == canonical
        for prefix in ("og:", "twitter:"):
            assert page.meta[prefix + "title"] == page.title
            assert page.meta[prefix + "description"] == desc
            image = page.meta[prefix + "image"]
            assert image.startswith(BASE) and (SITE / image.removeprefix(BASE)).is_file()
            assert page.meta[prefix + "image:alt"]
        targets.add(canonical)
        titles.add(page.title)
        descriptions.add(desc)
    sitemap = ET.parse(SITE / "sitemap.xml")
    urls = [el.text for el in sitemap.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    assert len(urls) >= 20 and len(urls) == len(set(urls))
    assert set(urls) == targets


def test_home_author_markup_and_theme_images():
    home = (SITE / "index.html").read_text(encoding="utf-8")
    schema = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', home).group(1))
    assert schema["@type"] == "LearningResource"
    assert schema["author"]["name"] == "Masoud Esmaeili"
    assert schema["url"] == BASE
    for name in ("index.html", "gallery.html"):
        source = (SITE / name).read_text(encoding="utf-8")
        light = re.findall(r'<img class="only-light"[^>]+alt="([^"]+)"', source)
        dark = re.findall(r'<img class="only-dark"[^>]+alt="([^"]+)"', source)
        assert light and light == dark
