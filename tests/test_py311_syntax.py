"""Python 3.11 cannot parse some f-strings that 3.12 accepts (PEP 701): a backslash inside a replacement field, or the same quote character
reused inside it. The code is written on 3.12, so this test finds those constructs and fails, which keeps the 3.11 CI jobs green."""
import io
import pathlib
import sys
import tokenize

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def offences(src: str):
    if sys.version_info < (3, 12):
        return []          # on 3.11 the interpreter itself rejects them
    out, stack, depth = [], [], 0
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.FSTRING_START:
            stack.append([tok.string[-1] if tok.string[-1] in "'\"" else '"', 0, tok.string])
        elif tok.type == tokenize.FSTRING_END:
            stack.pop()
        elif stack:
            top = stack[-1]
            if tok.type == tokenize.OP and tok.string == "{" and top[1] == 0 or (tok.type == tokenize.OP and tok.string == "{" and top[1] > 0):
                top[1] += 1
            elif tok.type == tokenize.OP and tok.string == "}" and top[1] > 0:
                top[1] -= 1
            elif top[1] > 0:
                if "\\" in tok.string:
                    out.append((tok.start[0], "backslash inside a replacement field"))
                if tok.type == tokenize.STRING and tok.string[:1] == top[0] and len(top[2]) == 2 and not tok.string.startswith(top[0] * 3):
                    out.append((tok.start[0], "same quote reused inside a replacement field"))
    return out


def test_no_python_312_only_fstring_constructs():
    bad = []
    for base in ("src", "scripts", "tests", "lessons"):
        for p in (ROOT / base).rglob("*.py"):
            for line, why in offences(p.read_text(encoding="utf8")):
                bad.append(f"{p.relative_to(ROOT).as_posix()}:{line} {why}")
    assert not bad, bad


@pytest.mark.skipif(sys.version_info < (3, 12), reason="the detector needs the Python 3.12 tokenizer")
def test_detector_can_fail():
    assert offences("x = f'{\"a\\\"b\"}'\n") or offences("y = f\"{d[\"k\"]}\"\n")
    assert not offences("z = f'{d[\"k\"]}'\n")
