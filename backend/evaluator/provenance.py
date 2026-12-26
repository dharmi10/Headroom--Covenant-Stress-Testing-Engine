"""Which revision of the code produced a run.

The audit trail has to answer "can I reproduce this number?", and that needs
two different facts, so this module reports both:

* **The rules version** is bumped by hand whenever the arithmetic changes. It
  is the claim a human makes about the behaviour.
* **The commit** is read from ``.git`` and is the claim the repository makes
  about the source. It is what someone checks out to re-run the figure.

Keeping only the rules version would make two different builds indistinguishable
in the trail; keeping only the commit would make an arithmetic change invisible
in a shallow clone with no history. The evaluator version is both, joined, and
it goes into the canonical payload, so a run produced by different code gets a
different output hash.

The commit is read with the standard library rather than by running ``git``:
this is imported on every evaluation path, including inside property tests, and
a subprocess per import is a cost the audit trail does not need to pay.

**What this does not establish.** It identifies a commit, not a working tree. A
run produced from an edited checkout carries the commit it was edited from, so
the trail says where the code came from, not that nobody had touched it. The
guard against that is the test suite, not this string.
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

#: Bumped by hand when the arithmetic changes. Not derived from the commit:
#: most commits do not change a rule, and a version that moved on every commit
#: would say nothing about behaviour.
RULES_VERSION = "evaluator-1"

#: Set this when building somewhere ``.git`` does not exist, such as a
#: container image, so the trail still names the revision it was built from.
VERSION_ENV = "HEADROOM_EVALUATOR_VERSION"

#: Enough of the hash to identify a commit in a repository this size, short
#: enough to read in a trail beside a dozen other identifiers.
SHA_CHARS = 12

_SHA_RE = re.compile(r"^[0-9a-f]{40,64}$")


#: The file that marks this project's checkout. The commit is only read from a
#: repository rooted at the directory holding it.
PROJECT_MARKER = Path("backend") / "__init__.py"


def project_root(start: Path | None = None) -> Path | None:
    """The directory this package was imported from, or ``None``.

    Searching for ``.git`` by walking up until one appears is wrong, and the
    test for "no repository" caught it: on a machine where some ancestor of the
    install path is itself a checkout - a temp directory, a home directory kept
    in git - the walk escapes into an unrelated repository and the trail quotes
    its commit. A commit from the wrong repository is worse than no commit,
    because it reads as provenance. So the search stops at the directory that
    holds this package, and looks no higher.
    """
    here = start or Path(__file__).resolve().parent
    for directory in (here, *here.parents):
        if (directory / PROJECT_MARKER).is_file():
            return directory
    return None


def _git_dir(root: Path) -> Path | None:
    """``root``'s own ``.git``, following a worktree pointer. Never upwards."""
    candidate = root / ".git"
    if candidate.is_dir():
        return candidate
    if not candidate.is_file():
        return None
    # A worktree or submodule: the file holds "gitdir: <path>".
    try:
        pointer = candidate.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not pointer.startswith("gitdir:"):
        return None
    target = Path(pointer.split(":", 1)[1].strip())
    if not target.is_absolute():
        target = (root / target).resolve()
    return target if target.is_dir() else None


def _read_ref(git_dir: Path, ref: str) -> str | None:
    """Resolve a ref to a commit, from its loose file or from packed-refs."""
    loose = git_dir / ref
    try:
        if loose.is_file():
            value = loose.read_text(encoding="utf-8").strip()
            return value if _SHA_RE.match(value) else None
    except OSError:
        return None
    packed = git_dir / "packed-refs"
    try:
        if not packed.is_file():
            return None
        for line in packed.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith(("#", "^")):
                continue
            sha, _, name = line.partition(" ")
            if name.strip() == ref and _SHA_RE.match(sha):
                return sha
    except OSError:
        return None
    return None


def git_commit(root: Path | None = None) -> str | None:
    """The commit at ``HEAD`` of the checkout at ``root``.

    ``root`` defaults to :func:`project_root`. Returns ``None`` rather than
    raising whenever there is nothing trustworthy to read: an audit trail with
    no commit in it is a smaller problem than an evaluator that will not run
    outside a git checkout, and the caller falls back to the rules version.
    """
    root = root or project_root()
    if root is None:
        return None
    git_dir = _git_dir(root)
    if git_dir is None:
        return None
    try:
        head = (git_dir / "HEAD").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if head.startswith("ref:"):
        return _read_ref(git_dir, head.split(":", 1)[1].strip())
    return head if _SHA_RE.match(head) else None  # detached HEAD


@lru_cache(maxsize=1)
def evaluator_version() -> str:
    """The rules version, with the commit that produced it where known."""
    override = os.environ.get(VERSION_ENV)
    if override:
        return override
    commit = git_commit()
    if commit is None:
        return RULES_VERSION
    return RULES_VERSION + "+" + commit[:SHA_CHARS]
