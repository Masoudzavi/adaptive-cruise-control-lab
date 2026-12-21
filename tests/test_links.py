"""Every relative link, script, stylesheet, image and #fragment in the built site must resolve."""
import pathlib
import re
from html.parser import HTMLParser
from urllib.parse import unquote, urldefrag

SITE = pathlib.Path(__file__).resolve().parents[1] / "site"
REPO = "https://github.com/Masoudzavi/adaptive-cruise-control-lab"
PROFILE = "https://github.com/Masoudzavi"
PAGES = "https://masoudzavi.github.io/adaptive-cruise-control-lab/"


class P(HTMLParser):
    def __init__(self):
        super().__init__(); self.refs, self.ids = [], set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"): self.ids.add(a["id"])
        if tag == "a" and a.get("name"): self.ids.add(a["name"])
        for k in ("href", "src"):
            if a.get(k) is not None: self.refs.append((tag, a[k]))


def _parse(p):
    q = P(); q.feed(p.read_text(encoding="utf8")); return q


def check():
    pages = {p: _parse(p) for p in SITE.rglob("*.html")}
    bad = []
    for p, q in pages.items():
        for tag, ref in q.refs:
            if re.match(r"(https?:|mailto:|data:|javascript:|#?$)", ref) and not ref.startswith("#"):
                if ref.startswith(("http:", "https:")) and not (
                    ref == PROFILE or ref == REPO or ref.startswith(REPO + "/")
                    or (tag == "link" and ref.startswith(PAGES))
                ): bad.append((p.name, ref, "external link"))
                continue
            path, frag = urldefrag(ref)
            target = (p.parent / unquote(path)).resolve() if path else p
            if not target.exists(): bad.append((p.relative_to(SITE).as_posix(), ref, "missing file")); continue
            if frag and target.suffix == ".html" and target in pages and frag not in pages[target].ids:
                bad.append((p.relative_to(SITE).as_posix(), ref, "missing anchor"))
    return bad, len(pages)


def test_all_links_resolve_and_nothing_is_external():
    bad, n = check()
    assert n >= 20 and not bad, bad[:15]


def test_link_checker_can_fail(tmp_path, monkeypatch):
    import sys
    mod = sys.modules[__name__]
    (tmp_path / "a.html").write_text('<a href="b.html">x</a><a href="a.html#nope">y</a><a href="https://example.com">z</a><p id="ok"></p>', encoding="utf8")
    monkeypatch.setattr(mod, "SITE", tmp_path)
    bad, _ = mod.check()
    assert {b[2] for b in bad} == {"missing file", "missing anchor", "external link"}
