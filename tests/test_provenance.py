"""Which revision of the code the audit trail says produced a run.

The PRD asks the trail to record "the evaluator version (git commit)". These
tests cover the three things that matters for: that the commit is read
correctly from the layouts git actually uses, that it never raises just
because the code is running outside a checkout, and that a run carries it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.evaluator.provenance import (
    PROJECT_MARKER,
    RULES_VERSION,
    SHA_CHARS,
    VERSION_ENV,
    evaluator_version,
    git_commit,
    project_root,
)
from backend.evaluator.run import EVALUATOR_VERSION

SHA = "0123456789abcdef0123456789abcdef01234567"
OTHER = "fedcba9876543210fedcba9876543210fedcba98"


@pytest.fixture(autouse=True)
def _uncached():
    """``evaluator_version`` caches, so each test starts from a clean read."""
    evaluator_version.cache_clear()
    yield
    evaluator_version.cache_clear()


def _repo(tmp_path: Path, head: str) -> Path:
    git = tmp_path / ".git"
    git.mkdir()
    (git / "HEAD").write_text(head, encoding="utf-8")
    return tmp_path


# -- reading the commit ------------------------------------------------------


def test_a_commit_is_read_from_a_loose_ref(tmp_path):
    root = _repo(tmp_path, "ref: refs/heads/main\n")
    ref = root / ".git" / "refs" / "heads"
    ref.mkdir(parents=True)
    (ref / "main").write_text(SHA + "\n", encoding="utf-8")
    assert git_commit(root) == SHA


def test_a_commit_is_read_from_packed_refs_when_the_loose_ref_is_gone(tmp_path):
    # git packs refs as a repository ages, and then the loose file simply does
    # not exist. A trail that lost the commit after `git gc` would be useless.
    root = _repo(tmp_path, "ref: refs/heads/main\n")
    (root / ".git" / "packed-refs").write_text(
        "# pack-refs with: peeled fully-peeled sorted\n"
        + OTHER
        + " refs/heads/other\n"
        + SHA
        + " refs/heads/main\n"
        + "^" + OTHER + "\n",
        encoding="utf-8",
    )
    assert git_commit(root) == SHA


def test_a_detached_head_is_its_own_commit(tmp_path):
    assert git_commit(_repo(tmp_path, SHA + "\n")) == SHA


def test_a_worktree_follows_its_gitdir_pointer(tmp_path):
    # `git worktree add` and submodules write .git as a file, not a directory.
    real = tmp_path / "real.git"
    (real / "refs" / "heads").mkdir(parents=True)
    (real / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (real / "refs" / "heads" / "main").write_text(SHA + "\n", encoding="utf-8")
    tree = tmp_path / "tree"
    tree.mkdir()
    (tree / ".git").write_text("gitdir: " + str(real) + "\n", encoding="utf-8")
    assert git_commit(tree) == SHA


def test_the_project_root_is_the_directory_holding_the_package():
    assert (project_root() / PROJECT_MARKER).is_file()


def test_the_search_stops_at_the_project_root_and_does_not_climb_higher(tmp_path):
    # The first version of this walked up until it found a .git, and this test
    # failed: the temp directory sat inside an unrelated checkout, so the trail
    # quoted that repository's commit. A commit from the wrong repository is
    # worse than none, because it reads as provenance.
    outer = _repo(tmp_path, SHA + "\n")
    inner = outer / "nested" / "install"
    (inner / "backend").mkdir(parents=True)
    (inner / PROJECT_MARKER).write_text("", encoding="utf-8")
    assert project_root(inner) == inner
    assert git_commit(inner) is None


# -- when there is no commit to read -----------------------------------------


def test_no_repository_is_not_an_error(tmp_path):
    # An evaluator that refused to run outside a git checkout would be a worse
    # problem than a trail with no commit in it.
    assert git_commit(tmp_path) is None


def test_an_installed_package_with_no_checkout_above_it_has_no_commit(tmp_path):
    assert project_root(tmp_path) is None


def test_a_ref_that_points_nowhere_is_not_a_commit(tmp_path):
    assert git_commit(_repo(tmp_path, "ref: refs/heads/deleted\n")) is None


def test_a_head_that_is_not_a_hash_is_refused(tmp_path):
    # Better no commit than a trail that quotes junk as a revision.
    assert git_commit(_repo(tmp_path, "not a commit at all\n")) is None


def test_a_gitdir_pointer_to_nothing_is_refused(tmp_path):
    tree = tmp_path / "tree"
    tree.mkdir()
    (tree / ".git").write_text("gitdir: " + str(tmp_path / "missing") + "\n", encoding="utf-8")
    assert git_commit(tree) is None


# -- the version string ------------------------------------------------------


def test_the_version_is_the_rules_version_and_the_commit():
    version = evaluator_version()
    rules, _, commit = version.partition("+")
    assert rules == RULES_VERSION
    # This repository is a git checkout, so the run should carry a commit.
    assert len(commit) == SHA_CHARS
    assert commit == (git_commit() or "")[:SHA_CHARS]


def test_an_environment_override_wins_for_builds_without_a_checkout(monkeypatch):
    monkeypatch.setenv(VERSION_ENV, "evaluator-1+image-2026-12-26")
    evaluator_version.cache_clear()
    assert evaluator_version() == "evaluator-1+image-2026-12-26"


def test_an_empty_override_is_ignored_rather_than_blanking_the_version(monkeypatch):
    monkeypatch.setenv(VERSION_ENV, "")
    evaluator_version.cache_clear()
    assert evaluator_version().startswith(RULES_VERSION)


def test_the_version_is_stable_within_a_process():
    # It goes into the canonical payload, so two runs in one process must not
    # disagree about which code produced them.
    assert evaluator_version() == evaluator_version()


def test_a_run_carries_the_resolved_version():
    assert EVALUATOR_VERSION.startswith(RULES_VERSION)
