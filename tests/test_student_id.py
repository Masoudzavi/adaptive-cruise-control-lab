"""The student ID must appear nowhere: not in the tree, not in the git history. See tests/idscan.py for how CI supplies it."""
import hashlib
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import idscan  # noqa: E402


def _repo(tmp_path, content: bytes, fname="note.txt"):
    r = tmp_path / "r"; r.mkdir(parents=True)
    run = lambda *a: subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], check=True, capture_output=True)  # noqa: E731
    run("init", "-q"); (r / fname).write_bytes(content); run("add", "-A"); run("commit", "-qm", "c")
    return r, run


FAKE = "9876543"   # a made-up number for the self-test only, not anyone's ID


def test_scanner_finds_a_planted_id_in_tree_and_in_history(tmp_path):
    for m in (idscan.make_matcher(pattern=FAKE), idscan.make_matcher(sha256=hashlib.sha256(FAKE.encode()).hexdigest(), length=len(FAKE))):
        r, run = _repo(tmp_path / ("a" if m is None else str(id(m))), f"hello {FAKE} world".encode())
        assert idscan.scan_tree(r, m) and idscan.scan_history(r, m)
        # removed from the tree but still in history: the history scan must still find it, the tree scan must not
        (r / "note.txt").write_bytes(b"clean"); run("commit", "-qam", "remove")
        assert not idscan.scan_tree(r, m) and idscan.scan_history(r, m)


def test_scanner_finds_the_id_in_a_file_name_and_ignores_other_numbers(tmp_path):
    m = idscan.make_matcher(pattern=FAKE)
    r, _ = _repo(tmp_path, b"nothing here 12345678", fname=f"report_{FAKE}.docx")
    assert any("file name" in h for h in idscan.scan_tree(r, m))
    r2, _ = _repo(tmp_path / "b", b"1234567 and 98765432 are other numbers")
    m2 = idscan.make_matcher(sha256=hashlib.sha256(FAKE.encode()).hexdigest(), length=len(FAKE))
    assert not idscan.scan_tree(r2, m2) and not idscan.scan_history(r2, m2)


@pytest.mark.skipif(idscan.matcher_from_env() is None, reason="STUDENT_ID_PATTERN or STUDENT_ID_SHA256 + STUDENT_ID_LENGTH not set (provided as a CI secret)")
def test_repository_tree_and_history_do_not_contain_the_student_id():
    m = idscan.matcher_from_env()
    hits = idscan.scan_tree(ROOT, m) + idscan.scan_history(ROOT, m)
    assert not hits, "the student ID was found (details withheld on purpose): " + str(len(hits)) + " location(s); locations: " + "; ".join(h.split(" (")[0] for h in hits[:5])


def test_the_ci_workflow_passes_the_secret_to_the_tests():
    y = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf8")
    assert "STUDENT_ID_SHA256" in y and "secrets.STUDENT_ID_SHA256" in y and "STUDENT_ID_LENGTH" in y
