"""Rule 5 (CLAUDE.md): no hand-typed numbers or counts in the prose of the site, the lessons, the README generator or the page scripts.
Generated values ({{v:..}}, {{n:..}}, f-string and template fields) are removed before scanning; what is left must be on the allow-list."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numeric_scan as ns  # noqa: E402

ALLOW = json.loads((ROOT / "tests/numeric_allowlist.json").read_text(encoding="utf8"))


def _allowed(name, lit, ctx):
    return any(a["file"] == name.split("/")[-1] and a["literal"] == lit and a["context"] in ctx and a["reason"] for a in ALLOW)


def test_no_unlisted_numeric_literal_in_prose():
    bad = [(n, lit, ctx) for n, lit, ctx in ns.scan() if not _allowed(n, lit, ctx)]
    assert not bad, "hand-typed numbers (generate them from data, or justify them in tests/numeric_allowlist.json):\n" + "\n".join(f"{n}: {lit!r} in ...{ctx}..." for n, lit, ctx in bad[:40])


def test_every_allowlist_entry_is_still_needed_and_justified():
    found = ns.scan()
    for a in ALLOW:
        assert len(a["reason"]) > 20, a
        assert any(a["file"] == n.split("/")[-1] and a["literal"] == lit and a["context"] in ctx for n, lit, ctx in found), f"stale allow-list entry: {a}"


def test_scanner_can_fail_negative_cases():
    # a typed measurement, a typed percentage and typed counts must all be flagged
    assert [l for l, _ in ns.literals("The follower brakes at 3.5 m/s² and stops in 12 s.")]
    assert [l for l, _ in ns.literals("The Lyapunov bound is about 20× too pessimistic.")]
    assert [l for l, _ in ns.literals("This site has ten lessons and nine figures.")]
    # generated values and math are not flagged
    assert not [l for l, _ in ns.literals("The gain is {{v:kP}} and $k_P = 0.5$ and {V[\"x\"]} and ${K.gap_short_m} m.")]
    # solutions of exercises are scanned, questions are not
    assert [l for l, _ in ns.literals('<details class="exercise"><summary>1.1 Take 15 m</summary><div><details class="solution"><summary>Show</summary><p>It is 0.57 g.</p></details></div></details>')] == ["0.57"]
