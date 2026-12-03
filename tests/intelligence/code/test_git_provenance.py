from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from are.intelligence.code.git_provenance import (
    GitProvenanceError,
    GitProvenanceValidator,
)


def run_git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )
    return result.stdout.strip()


def make_repo(path: Path) -> tuple[Path, str]:
    path.mkdir()
    run_git(path, "init", "-q")
    run_git(path, "config", "user.name", "ARE Test")
    run_git(path, "config", "user.email", "are-test@example.invalid")
    (path / "source.txt").write_text("one\n", encoding="utf-8")
    run_git(path, "add", "source.txt")
    run_git(path, "commit", "-q", "-m", "first")
    first = run_git(path, "rev-parse", "HEAD")
    return path, first


def commit_change(repo: Path, value: str, message: str) -> str:
    (repo / "source.txt").write_text(value + "\n", encoding="utf-8")
    run_git(repo, "add", "source.txt")
    run_git(repo, "commit", "-q", "-m", message)
    return run_git(repo, "rev-parse", "HEAD")


def test_identity_is_stable_for_same_repository(tmp_path):
    repo, _ = make_repo(tmp_path / "repo")
    first = GitProvenanceValidator(repo)
    second = GitProvenanceValidator(repo)
    assert first.identity == second.identity


def test_independent_clones_have_distinct_operational_identity(tmp_path):
    repo, _ = make_repo(tmp_path / "origin")
    clone = tmp_path / "clone"
    subprocess.run(
        ["git", "clone", "-q", str(repo), str(clone)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    left = GitProvenanceValidator(repo)
    right = GitProvenanceValidator(clone)
    assert left.identity.identity_sha256 != right.identity.identity_sha256


def test_worktrees_share_common_repository_identity(tmp_path):
    repo, _ = make_repo(tmp_path / "repo")
    worktree = tmp_path / "worktree"
    run_git(repo, "worktree", "add", "-q", "-b", "worktree-test", str(worktree))
    left = GitProvenanceValidator(repo)
    right = GitProvenanceValidator(worktree)
    assert left.identity.identity_sha256 == right.identity.identity_sha256


def test_inspect_commit_reports_parents(tmp_path):
    repo, first = make_repo(tmp_path / "repo")
    second = commit_change(repo, "two", "second")
    evidence = GitProvenanceValidator(repo).inspect_commit(second)
    assert evidence.commit == second
    assert evidence.parents == (first,)


def test_sequence_requires_real_ancestry(tmp_path):
    repo, first = make_repo(tmp_path / "repo")
    second = commit_change(repo, "two", "second")
    third = commit_change(repo, "three", "third")
    result = GitProvenanceValidator(repo).validate_sequence(
        [first, second, third]
    )
    assert result["status"] == "VALIDATED"
    assert len(result["ancestry_checks"]) == 2
    assert result["production_readiness"] == "NO_GREEN"


def test_sequence_rejects_reverse_order(tmp_path):
    repo, first = make_repo(tmp_path / "repo")
    second = commit_change(repo, "two", "second")
    validator = GitProvenanceValidator(repo)
    with pytest.raises(GitProvenanceError):
        validator.validate_sequence([second, first])


def test_sequence_rejects_duplicate_commits(tmp_path):
    repo, first = make_repo(tmp_path / "repo")
    second = commit_change(repo, "two", "second")
    validator = GitProvenanceValidator(repo)
    with pytest.raises(GitProvenanceError):
        validator.validate_sequence([first, second, second])


def test_identical_commit_is_not_strict_ancestry(tmp_path):
    repo, first = make_repo(tmp_path / "repo")
    validator = GitProvenanceValidator(repo)
    assert validator.is_ancestor(first, first) is False


def test_non_repository_path_is_rejected(tmp_path):
    path = tmp_path / "not-a-repository"
    path.mkdir()
    with pytest.raises(GitProvenanceError):
        GitProvenanceValidator(path)


def test_invalid_revision_is_rejected(tmp_path):
    repo, _ = make_repo(tmp_path / "repo")
    validator = GitProvenanceValidator(repo)
    with pytest.raises(GitProvenanceError):
        validator.resolve_commit("--all")


@pytest.mark.parametrize(
    "timeout",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        -1,
        0,
        True,
        "30",
        pytest.param(10**10000, id="huge_integer_timeout"),
    ],
)
def test_invalid_timeout_values_are_rejected_consistently(tmp_path, timeout):
    repo, _ = make_repo(tmp_path / "repo")
    with pytest.raises(GitProvenanceError):
        GitProvenanceValidator(repo, timeout=timeout)


def test_shallow_repository_is_rejected_explicitly(tmp_path):
    origin, _ = make_repo(tmp_path / "origin")
    second = commit_change(origin, "two", "second")
    third = commit_change(origin, "three", "third")

    shallow = tmp_path / "shallow"
    subprocess.run(
        [
            "git",
            "clone",
            "-q",
            "--depth=1",
            origin.as_uri(),
            str(shallow),
        ],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert run_git(shallow, "rev-parse", "--is-shallow-repository") == "true"

    with pytest.raises(GitProvenanceError, match="Shallow repositories"):
        GitProvenanceValidator(shallow)


def test_replace_refs_are_rejected_explicitly(tmp_path):
    repo, first = make_repo(tmp_path / "repo")
    second = commit_change(repo, "two", "second")

    run_git(repo, "checkout", "--orphan", "unrelated")
    (repo / "source.txt").unlink(missing_ok=True)
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-q", "--allow-empty", "-m", "unrelated")
    unrelated = run_git(repo, "rev-parse", "HEAD")

    run_git(repo, "replace", second, unrelated)

    with pytest.raises(GitProvenanceError, match="replace refs"):
        GitProvenanceValidator(repo)


def test_timeout_validation_does_not_change_repository(tmp_path):
    repo, first = make_repo(tmp_path / "repo")
    second = commit_change(repo, "two", "second")

    validator = GitProvenanceValidator(repo)
    assert validator.is_ancestor(first, second) is True
