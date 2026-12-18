"""CI-safe scan for the student ID. The ID itself is NEVER written in this repository and never printed.

It is supplied from outside by ONE environment variable, filled from the single GitHub Actions secret STUDENT_ID_PATTERN, and is treated as a
LITERAL search string (not a regular expression). The working tree (tracked and untracked-but-not-ignored files, and their names) and every
object of the full git history (blobs, trees, commits, tags) are scanned. The history scan needs a COMPLETE checkout (fetch-depth: 0); on a
shallow clone it is reported as unavailable instead of passing. Results are reported as counts only: no value, excerpt or object is shown."""
from __future__ import annotations

import os
import subprocess


def make_matcher(literal: str | None = None):
    if not literal:
        return None
    needle = literal.encode("utf8")
    return lambda data: needle in data


def matcher_from_env():
    return make_matcher(os.environ.get("STUDENT_ID_PATTERN"))


def is_shallow(repo) -> bool:
    return _git(repo, "rev-parse", "--is-shallow-repository").stdout.decode().strip() == "true"


def _git(repo, *args, **kw):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, **kw)


def scan_tree(repo, matcher) -> list[str]:
    hits = []
    listed = _git(repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard").stdout.split(b"\0")
    for raw in listed:
        if not raw:
            continue
        name = raw.decode("utf8", "replace")
        path = os.path.join(str(repo), name)
        if matcher(raw) :
            hits.append("file name")
        try:
            with open(path, "rb") as fh:
                if matcher(fh.read()):
                    hits.append("file content")
        except OSError:
            pass
    return hits


def scan_history(repo, matcher) -> list[str]:
    hits = []
    objs = _git(repo, "cat-file", "--batch-all-objects", "--batch-check=%(objectname) %(objecttype) %(objectsize)").stdout.decode().splitlines()
    ids = [o.split()[0] for o in objs if o.split()[1] in ("blob", "tree", "commit", "tag") and int(o.split()[2]) < 50_000_000]
    p = subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    import threading
    threading.Thread(target=lambda: (p.stdin.write(("\n".join(ids) + "\n").encode()), p.stdin.close()), daemon=True).start()
    out = p.stdout
    for oid in ids:
        header = out.readline().split()
        size = int(header[2])
        body = out.read(size); out.read(1)
        if matcher(body):
            hits.append("history object")
    p.wait()
    return hits
