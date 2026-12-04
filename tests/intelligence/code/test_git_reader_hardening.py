import math
import subprocess

import pytest

from are.intelligence.code.git_reader import GitObjectReader, GitReadError


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ).stdout.decode().strip()


def make_repo(path, files):
    path.mkdir()
    git(path, "init", "-b", "main")
    git(path, "config", "user.email", "are-test@example.invalid")
    git(path, "config", "user.name", "ARE Test")

    for name, content in files.items():
        (path / name).write_bytes(content)

    git(path, "add", ".")
    git(path, "commit", "-m", "fixture")
    return path


@pytest.fixture
def repository(tmp_path):
    return make_repo(
        tmp_path / "repository",
        {"sample.ts": b"export const sample = 1;\n"},
    )


@pytest.mark.parametrize("timeout", [0, -1, True, float("nan"), float("inf")])
def test_rejects_invalid_git_timeout(tmp_path, timeout):
    repo = make_repo(tmp_path / "repo", {"a.ts": b"abc"})
    with pytest.raises(GitReadError):
        GitObjectReader(repo, timeout=timeout)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_blob_bytes": 0},
        {"max_total_bytes": 0},
        {"max_tree_entries": 0},
        {"max_tree_bytes": 0},
        {"max_blob_bytes": 20, "max_total_bytes": 10},
        {"max_tree_entries": True},
    ],
)
def test_rejects_invalid_limits(tmp_path, kwargs):
    repo = make_repo(tmp_path / "repo", {"a.ts": b"abc"})
    with pytest.raises(GitReadError):
        GitObjectReader(repo, **kwargs)


def test_rejects_duplicate_paths(repository):
    reader = GitObjectReader(repository)
    with pytest.raises(GitReadError, match="Duplicate"):
        reader.read_blobs("HEAD", ["sample.ts", "sample.ts"])


def test_rejects_tree_entry_limit(repository):
    (repository / "second.ts").write_text("export const x = 1;\n")
    git(repository, "add", "second.ts")
    git(repository, "commit", "-m", "second file")

    reader = GitObjectReader(repository, max_tree_entries=1)
    with pytest.raises(GitReadError, match="entry count"):
        reader.list_tree("HEAD")


def test_rejects_tree_byte_limit(repository):
    reader = GitObjectReader(repository, max_tree_bytes=1)
    with pytest.raises(GitReadError, match="byte size"):
        reader.list_tree("HEAD")


def test_rejects_oversized_blob_before_reading_content(repository, monkeypatch):
    reader = GitObjectReader(
        repository,
        max_blob_bytes=5,
        max_total_bytes=10,
    )
    original = reader._run
    blob_reads = []

    def tracked_run(*args, **kwargs):
        if args[:2] == ("cat-file", "blob"):
            blob_reads.append(args)
        return original(*args, **kwargs)

    monkeypatch.setattr(reader, "_run", tracked_run)

    with pytest.raises(GitReadError, match="maximum size"):
        reader.read_blob("HEAD", "sample.ts")

    assert blob_reads == []


def test_rejects_aggregate_blob_limit(tmp_path):
    repo = make_repo(
        tmp_path / "repo",
        {"a.ts": b"123456", "b.ts": b"abcdef"},
    )
    reader = GitObjectReader(
        repo,
        max_blob_bytes=8,
        max_total_bytes=10,
    )

    with pytest.raises(GitReadError, match="total size"):
        reader.read_blobs("HEAD", ["a.ts", "b.ts"])


def test_rejects_symlink_blob(tmp_path):
    repo = make_repo(tmp_path / "repo", {"target.ts": b"content"})
    (repo / "link.ts").symlink_to("target.ts")
    git(repo, "add", "link.ts")
    git(repo, "commit", "-m", "add symlink")

    reader = GitObjectReader(repo)
    with pytest.raises(GitReadError, match="Symbolic links"):
        reader.read_blob("HEAD", "link.ts")


def test_list_tree_kills_process_on_timeout(tmp_path, monkeypatch):
    import sys

    repo = make_repo(tmp_path / "timeout-repo", {"a.ts": b"abc"})
    reader = GitObjectReader(repo, timeout=0.15)

    sleeper = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    def fake_popen(*args, **kwargs):
        return sleeper

    monkeypatch.setattr(
        "are.intelligence.code.git_reader.subprocess.Popen",
        fake_popen,
    )

    try:
        with pytest.raises(GitReadError, match="timed out"):
            reader.list_tree("HEAD")

        assert sleeper.poll() is not None
    finally:
        if sleeper.poll() is None:
            sleeper.kill()
            sleeper.wait()


def test_list_tree_accepts_fragmented_output(repository, monkeypatch):
    import os

    original_read = os.read

    def fragmented_read(fd, size):
        return original_read(fd, min(size, 3))

    monkeypatch.setattr(
        "are.intelligence.code.git_reader.os.read",
        fragmented_read,
    )

    reader = GitObjectReader(repository)
    entries = reader.list_tree("HEAD")

    assert [entry.path for entry in entries] == ["sample.ts"]


def test_operation_total_limit_prevents_blob_content_read(repository, monkeypatch):
    reader = GitObjectReader(
        repository,
        max_blob_bytes=1024,
        max_total_bytes=2048,
    )
    original = reader._run
    blob_reads = []

    def tracked_run(*args, **kwargs):
        if args[:2] == ("cat-file", "blob"):
            blob_reads.append(args)
        return original(*args, **kwargs)

    monkeypatch.setattr(reader, "_run", tracked_run)

    with pytest.raises(GitReadError, match="total size"):
        reader.read_blobs("HEAD", ["sample.ts"], max_total_bytes=1)

    assert blob_reads == []


@pytest.mark.parametrize("limit", [0, -1, True, 1.5])
def test_rejects_invalid_operation_total_limit(repository, limit):
    reader = GitObjectReader(repository)

    with pytest.raises(GitReadError, match="operation max_total_bytes"):
        reader.read_blobs("HEAD", ["sample.ts"], max_total_bytes=limit)

def make_repo_with_object_format(path, files, object_format):
    path.mkdir()
    git(path, "init", "--object-format=" + object_format, "-b", "main")
    git(path, "config", "user.email", "are-test@example.invalid")
    git(path, "config", "user.name", "ARE Test")

    for name, content in files.items():
        (path / name).write_bytes(content)

    git(path, "add", ".")
    git(path, "commit", "-m", "object format fixture")
    return path


@pytest.mark.parametrize(
    ("object_format", "expected_length"),
    [("sha1", 40), ("sha256", 64)],
)
def test_git_reader_validates_real_sha1_and_sha256_repositories(
    tmp_path, object_format, expected_length
):
    repo = make_repo_with_object_format(
        tmp_path / object_format,
        {"sample.ts": b"export const value = 42;\\n"},
        object_format,
    )

    reader = GitObjectReader(repo)
    commit = reader.resolve_commit("HEAD")

    assert reader.object_format == object_format
    assert len(commit) == expected_length
    assert all(char in "0123456789abcdef" for char in commit)

    blobs = reader.read_blobs_at_commit(commit, ["sample.ts"])
    assert len(blobs) == 1
    assert blobs[0].commit == commit
    assert blobs[0].content == b"export const value = 42;\\n"


@pytest.mark.parametrize(
    "malformed",
    [
        "g" * 40,
        "A" * 40,
        "a" * 39,
        "a" * 64,
    ],
)
def test_resolve_commit_rejects_malformed_resolved_object_ids(
    repository, monkeypatch, malformed
):
    reader = GitObjectReader(repository)
    monkeypatch.setattr(reader, "_run", lambda *args, **kwargs: malformed)

    with pytest.raises(GitReadError, match="Unexpected commit object ID"):
        reader.resolve_commit("HEAD")


@pytest.mark.parametrize(
    ("object_format", "wrong_length"),
    [
        ("sha1", 64),
        ("sha256", 40),
    ],
)
def test_read_blobs_at_commit_rejects_wrong_object_format_length(
    tmp_path, object_format, wrong_length
):
    repo = make_repo_with_object_format(
        tmp_path / object_format,
        {"sample.ts": b"content\\n"},
        object_format,
    )
    reader = GitObjectReader(repo)

    with pytest.raises(
        GitReadError,
        match="full lowercase commit object ID",
    ):
        reader.read_blobs_at_commit("a" * wrong_length, ["sample.ts"])
