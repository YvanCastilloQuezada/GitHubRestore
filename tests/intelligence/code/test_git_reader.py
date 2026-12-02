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
