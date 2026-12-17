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
    m = idscan.make_matcher(FAKE)
    r, run = _repo(tmp_path, f"hello {FAKE} world".encode())
    assert idscan.scan_tree(r, m) and idscan.scan_history(r, m)
    # removed from the tree but still in history: the history scan must still find it, the tree scan must not
    (r / "note.txt").write_bytes(b"clean"); run("commit", "-qam", "remove")
    assert not idscan.scan_tree(r, m) and idscan.scan_history(r, m)


def test_scanner_finds_the_id_in_a_file_name_and_ignores_other_numbers(tmp_path):
    m = idscan.make_matcher(FAKE)
    r, _ = _repo(tmp_path, b"nothing here 12345678", fname=f"report_{FAKE}.docx")
    assert "file name" in idscan.scan_tree(r, m)
    r2, _ = _repo(tmp_path / "b", b"1234567 and 87654321 are other numbers")
    assert not idscan.scan_tree(r2, m) and not idscan.scan_history(r2, m)


def test_pattern_is_a_literal_not_a_regular_expression(tmp_path):
    r, _ = _repo(tmp_path, b"abc 12345 xyz")
    assert not idscan.scan_tree(r, idscan.make_matcher("1.*5"))      # would match as a regex, must not as a literal
    assert idscan.scan_tree(r, idscan.make_matcher("12345"))


def test_results_never_contain_the_value_or_an_excerpt(tmp_path):
    r, _ = _repo(tmp_path, f"secret {FAKE} here".encode(), fname="a.txt")
    hits = idscan.scan_tree(r, idscan.make_matcher(FAKE)) + idscan.scan_history(r, idscan.make_matcher(FAKE))
    assert hits and all(FAKE not in h and "secret" not in h and "a.txt" not in h for h in hits)


def test_shallow_clones_are_detected_as_unavailable(tmp_path):
    r, _ = _repo(tmp_path / "full", b"x")
    c = tmp_path / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", r.as_uri(), str(c)], check=True, capture_output=True)
    assert not idscan.is_shallow(r) and idscan.is_shallow(c)


@pytest.mark.skipif(idscan.matcher_from_env() is None, reason="UNAVAILABLE: the STUDENT_ID_PATTERN secret is not set, so the student-ID check did NOT run")
def test_repository_tree_and_history_do_not_contain_the_student_id():
    assert not idscan.is_shallow(ROOT), "history scan unavailable: shallow checkout (use fetch-depth: 0)"
    m = idscan.matcher_from_env()
    tree, hist = idscan.scan_tree(ROOT, m), idscan.scan_history(ROOT, m)
    assert not tree and not hist, f"the student ID was found: {len(tree)} tree location(s), {len(hist)} history object(s) (details withheld on purpose)"


def test_the_ci_workflow_passes_the_secret_and_checks_out_full_history():
    y = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf8")
    assert "STUDENT_ID_PATTERN: ${{ secrets.STUDENT_ID_PATTERN }}" in y and "fetch-depth: 0" in y
    assert "STUDENT_ID_SHA256" not in y and "STUDENT_ID_LENGTH" not in y
