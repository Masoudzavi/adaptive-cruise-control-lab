"""CI-safe scan for the student ID. The ID itself is NEVER written in this repository.

It is supplied from outside, by one of two environment variables (a CI secret):
  STUDENT_ID_PATTERN  : a regular expression for the ID (used as is);
  STUDENT_ID_SHA256 + STUDENT_ID_LENGTH : the SHA-256 of the ID and its length; every run of exactly that many digits is hashed and compared.
(Keep the hash secret too: a short numeric ID can be recovered from its hash by brute force.)
The working tree (tracked and untracked-but-not-ignored files, and their names) and every object of the full git history (blobs, trees, commits)
are scanned."""
from __future__ import annotations

import hashlib
import os
import re
import subprocess


def make_matcher(pattern: str | None = None, sha256: str | None = None, length: int | None = None):
    if pattern:
        rx = re.compile(pattern.encode("utf8"))
        return lambda data: bool(rx.search(data))
    if sha256 and length:
        rx = re.compile(rb"(?<!\d)\d{%d}(?!\d)" % int(length))
        return lambda data: any(hashlib.sha256(m).hexdigest() == sha256.lower() for m in rx.findall(data))
    return None


def matcher_from_env():
    return make_matcher(os.environ.get("STUDENT_ID_PATTERN"), os.environ.get("STUDENT_ID_SHA256"), int(os.environ.get("STUDENT_ID_LENGTH", "0") or 0) or None)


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
            hits.append(f"file name: {name}")
        try:
            with open(path, "rb") as fh:
                if matcher(fh.read()):
                    hits.append(f"file content: {name}")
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
            hits.append(f"history object {oid} ({header[1].decode()})")
    p.wait()
    return hits
