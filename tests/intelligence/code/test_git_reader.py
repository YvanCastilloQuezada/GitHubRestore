import subprocess

import pytest

from are.intelligence.code.git_reader import (
    GitObjectReader,
    GitReadError,
)


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ).stdout.decode().strip()


@pytest.fixture
def repository(tmp_path):
    repo = tmp_path / "source.git"
    repo.mkdir()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.email", "are-test@example.invalid")
    git(repo, "config", "user.name", "ARE Test")

    (repo / "sample.ts").write_text(
        "export function geometry() { return 42; }\n",
        encoding="utf-8",
    )

    git(repo, "add", "sample.ts")
    git(repo, "commit", "-m", "initial source")

    return repo


def test_resolves_commit(repository):
    reader = GitObjectReader(repository)
    commit = reader.resolve_commit("HEAD")

    assert len(commit) in (40, 64)


def test_reads_historical_blob(repository):
    reader = GitObjectReader(repository)
    blob = reader.read_blob("HEAD", "sample.ts")

    assert blob.content.decode() == (
        "export function geometry() { return 42; }\n"
    )
    assert blob.size_bytes == len(blob.content)
    assert len(blob.content_sha256) == 64
    assert len(blob.blob_sha) in (40, 64)


def test_tree_lists_files(repository):
    reader = GitObjectReader(repository)
    entries = reader.list_tree("HEAD")

    assert any(
        entry.path == "sample.ts" and entry.object_type == "blob"
        for entry in entries
    )


def test_rejects_path_traversal(repository):
    reader = GitObjectReader(repository)

    with pytest.raises(GitReadError):
        reader.read_blob("HEAD", "../outside.txt")


def test_rejects_missing_file(repository):
    reader = GitObjectReader(repository)

    with pytest.raises(GitReadError):
        reader.read_blob("HEAD", "missing.ts")


def test_read_blobs_resolves_revision_only_once(repository, monkeypatch):
    reader = GitObjectReader(repository)
    original = reader.resolve_commit
    calls = []

    def tracked_resolve(revision):
        calls.append(revision)
        return original(revision)

    monkeypatch.setattr(reader, "resolve_commit", tracked_resolve)

    blobs = reader.read_blobs("HEAD", ["sample.ts"])

    assert len(blobs) == 1
    assert calls == ["HEAD"]


def test_read_blobs_keeps_pinned_commit_when_head_moves(repository, monkeypatch):
    reader = GitObjectReader(repository)
    pinned_commit = reader.resolve_commit("HEAD")

    original_list_tree = reader._list_tree_commit
    moved = []

    (repository / "sample.ts").write_text(
        "export function geometry() { return 99; }\n",
        encoding="utf-8",
    )
    git(repository, "add", "sample.ts")
    git(repository, "commit", "-m", "move HEAD during read")

    newer_commit = reader.resolve_commit("HEAD")
    assert newer_commit != pinned_commit

    def move_head_then_read(commit):
        moved.append(commit)
        git(repository, "update-ref", "HEAD", newer_commit)
        return original_list_tree(commit)

    monkeypatch.setattr(reader, "_list_tree_commit", move_head_then_read)

    blobs = reader.read_blobs(pinned_commit, ["sample.ts"])

    assert moved == [pinned_commit]
    assert blobs[0].commit == pinned_commit
    assert blobs[0].content.decode() == (
        "export function geometry() { return 42; }\n"
    )


def test_git_reader_disables_replace_objects(repository):
    reader = GitObjectReader(repository)
    assert reader._git_env["GIT_NO_REPLACE_OBJECTS"] == "1"


def test_read_blobs_at_commit_does_not_resolve_revision(repository, monkeypatch):
    reader = GitObjectReader(repository)
    commit = reader.resolve_commit("HEAD")

    def reject_resolution(_revision):
        raise AssertionError("Pinned commit must not be resolved again")

    monkeypatch.setattr(reader, "resolve_commit", reject_resolution)

    blobs = reader.read_blobs_at_commit(commit, ["sample.ts"])

    assert len(blobs) == 1
    assert blobs[0].commit == commit


@pytest.mark.parametrize("commit", ["", "abc123", "g" * 40, "A" * 40])
def test_read_blobs_at_commit_rejects_noncanonical_object_id(repository, commit):
    reader = GitObjectReader(repository)

    with pytest.raises(GitReadError, match="full lowercase commit"):
        reader.read_blobs_at_commit(commit, ["sample.ts"])
