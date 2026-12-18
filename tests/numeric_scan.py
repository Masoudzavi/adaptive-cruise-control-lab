"""Scanner used by tests/test_no_typed_numbers.py: finds numeric literals and number words in the PROSE of the site sources
(lessons, page builders, browser scripts, README generator). Generated values ({{v:...}}, f-string fields, template fields) are removed first."""
from __future__ import annotations

import ast
import html
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORDS = r"(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|twenty|thirty|forty|fifty|hundred)"
NOUNS = r"(?:lessons?|laborator(?:y|ies)|labs?|demos?|demonstrations?|figures?|layers?|diagrams?|pages?|times|fold|halvings|tests?|errata)"
WORD_COUNT = re.compile(rf"(?<![-\w]){WORDS}\b\s+(?:\w+\s+){{0,2}}?{NOUNS}\b", re.I)
WORDS_PREFIX = r"(?<![-\w])"
NUMBER = re.compile(r"(?<![\w.])[−-]?\d+(?:[.,]\d+)?(?:\s?(?:%|×))?")


STRUCTURAL = [
    r"\b\d+\s*·\s*(?=[A-Z])",                                               # layer tags "3 · Implementation"
    r"<summary>\s*\d+\.\d+\s",                                              # exercise ids
    r"(?i)\b(?:lessons?|level|section|line|errata|erratum|part|step|layer|exercise|hw|e|q)\s*\d+(?:\.\d+)*(?:\s*(?:,|and|to)\s*\d+)*",   # cross-references
    r"\b3-D\b|\bKaTeX \d[\d.]*|CC BY \d\.\d|\b2024-25\b|-3\.12|\b\d+(?:st|nd|rd|th)\b",
    r"\[1/s\]|\(2a\)|\bv²|g/\d|width=\"\d+\"|[A-Za-z_]+\d+\b",
]


def strip_markup(t: str) -> str:
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r'<details class="exercise"><summary>.*?</summary>', " ", t, flags=re.S)      # exercise QUESTIONS are problem statements, not results
    for pat in STRUCTURAL:
        t = re.sub(pat, " ", t)
    t = re.sub(r"<!--.*?-->", " ", t, flags=re.S)
    t = re.sub(r"<(pre|code|script|style|svg)\b.*?</\1>", " ", t, flags=re.S | re.I)
    t = re.sub(r"\$\$.*?\$\$", " ", t, flags=re.S)
    t = re.sub(r"\$[^$\n]+\$", " ", t)
    t = re.sub(r"\{\{.*?\}\}", " ", t, flags=re.S)
    t = re.sub(r"\{[^{}]*\}", " ", t)                # f-string / template fields
    t = re.sub(r"\$\{[^}]*\}", " ", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t)
    t = re.sub(r"https?://\S+|w3\.org/\S+|\b[\w./-]+\.(?:py|js|html|json|yaml|md|csv|mjs)\b", " ", t)
    return t


CSSISH = re.compile(r"[a-z-]+:\s*[\w.#%-]+\s*;|translate\(|^M[\d$ ]|rounding_size|\\s|\[0-9|font-weight|px\b|ASSERT")


def literals(text: str):
    if CSSISH.search(text) and not re.search(r"[A-Za-z]{4,} [a-z]{3,} [a-z]{3,}", re.sub(r"[a-z-]+:\s*[\w.#%-]+\s*;", "", text)):
        return
    t = strip_markup(text)
    for m in NUMBER.finditer(t):
        if m.group(0).strip() in ("0", "1", "2"):
            continue
        ctx = t[max(0, m.start() - 28): m.end() + 28].replace("\n", " ")
        yield m.group(0).strip(), ctx
    for m in WORD_COUNT.finditer(t):
        yield m.group(0), t[max(0, m.start() - 20): m.end() + 20].replace("\n", " ")


def py_strings(path: pathlib.Path):
    tree = ast.parse(path.read_text(encoding="utf8"))
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) > 12 and not (n.value.startswith("<!--meta")):
            yield n.value


def js_strings(path: pathlib.Path):
    src = path.read_text(encoding="utf8")
    for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"|`((?:[^`\\]|\\.)*)`', src, re.S):
        v = m.group(1) if m.group(1) is not None else m.group(2)
        if v and len(v) > 12 and re.search(r"[A-Za-z]{3}", v):
            yield v


def sources():
    out = []
    for p in sorted((ROOT / "lessons_src").glob("lesson_*.html")):
        out.append((p.relative_to(ROOT).as_posix(), p.read_text(encoding="utf8")))
    for n in ("scripts/p3_build_site.py", "scripts/p3e_pages.py", "scripts/p3d_build.py", "scripts/p3e_readme.py"):
        for s in py_strings(ROOT / n):
            out.append((n, s))
    for p in sorted((ROOT / "site/assets/js").rglob("*.js")):
        if "vendor" in p.parts:
            continue
        for s in js_strings(p):
            out.append((p.relative_to(ROOT).as_posix(), s))
    return out


def scan():
    found = []
    for name, text in sources():
        for lit, ctx in literals(text):
            found.append((name, lit, ctx))
    return found


if __name__ == "__main__":
    import collections
    f = scan()
    print(len(f), "literals")
    c = collections.Counter(n for n, _, _ in f)
    for k, v in c.most_common(): print(v, k)
