from __future__ import annotations

import hashlib
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path


class GitReadError(ValueError):
    """A Git object could not be read or validated."""


@dataclass(frozen=True)
class SourceBlob:
    repository: str
    commit: str
    path: str
    blob_sha: str
    content_sha256: str
    size_bytes: int
    content: bytes

    def evidence(self) -> dict:
        result = asdict(self)
        result.pop("content")
        return result


@dataclass(frozen=True)
class TreeEntry:
    mode: str
    object_type: str
    object_sha: str
    path: str


class GitObjectReader:
    """Read Git commits, trees and blobs without modifying the repository."""

    def __init__(self, repository: Path | str, timeout: int = 30):
        self.repository = Path(repository).expanduser().resolve()
        self.timeout = timeout

        if not self.repository.exists():
            raise GitReadError(f"Repository does not exist: {self.repository}")

        result = self._run("rev-parse", "--git-dir")
        if not result:
            raise GitReadError("Path is not a Git repository")

    def _run(self, *args: str, raw: bool = False) -> bytes | str:
        try:
            process = subprocess.run(
                ["git", "-C", str(self.repository), *args],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=self.timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitReadError(str(exc)) from exc

        if process.returncode != 0:
            message = process.stderr.decode("utf-8", "replace").strip()
            raise GitReadError(message or "Git command failed")

        return process.stdout if raw else process.stdout.decode(
            "utf-8", "strict"
        ).rstrip("\n")

    def resolve_commit(self, revision: str) -> str:
        if not revision or revision.startswith("-"):
            raise GitReadError("Invalid revision")

        result = self._run(
            "rev-parse",
            "--verify",
            "--end-of-options",
            f"{revision}^{{commit}}",
        )
        assert isinstance(result, str)

        if len(result) != 40 and len(result) != 64:
            raise GitReadError("Unexpected commit object ID")

        return result

    @staticmethod
    def _validate_path(path: str) -> str:
        if not path or path.startswith("/") or "\x00" in path:
            raise GitReadError("Invalid repository path")

        parts = path.split("/")
        if any(part in ("", ".", "..") for part in parts):
            raise GitReadError("Unsafe repository path")

        return path

    def list_tree(self, revision: str) -> list[TreeEntry]:
        commit = self.resolve_commit(revision)

        raw = self._run(
            "ls-tree",
            "-r",
            "-z",
            "--full-tree",
            commit,
            raw=True,
        )
        assert isinstance(raw, bytes)

        entries = []
        for record in raw.split(b"\x00"):
            if not record:
                continue

            try:
                metadata, path_bytes = record.split(b"\t", 1)
                mode, object_type, object_sha = (
                    metadata.decode("ascii").split(" ")
                )
                path = path_bytes.decode("utf-8", "surrogateescape")
            except (ValueError, UnicodeDecodeError) as exc:
                raise GitReadError("Invalid ls-tree record") from exc

            entries.append(
                TreeEntry(
                    mode=mode,
                    object_type=object_type,
                    object_sha=object_sha,
                    path=path,
                )
            )

        return entries


    def read_blobs(
        self,
        revision: str,
        paths: list[str],
    ) -> list[SourceBlob]:
        commit = self.resolve_commit(revision)
        entries = self.list_tree(commit)
        by_path = {entry.path: entry for entry in entries}

        results = []

        for requested_path in paths:
            path = self._validate_path(requested_path)
            entry = by_path.get(path)

            if entry is None:
                raise GitReadError(f"Missing file: {path}")

            if entry.object_type != "blob":
                raise GitReadError(f"Not a blob: {path}")

            content = self._run(
                "cat-file", "blob", entry.object_sha, raw=True
            )
            assert isinstance(content, bytes)

            results.append(
                SourceBlob(
                    repository=str(self.repository),
                    commit=commit,
                    path=path,
                    blob_sha=entry.object_sha,
                    content_sha256=hashlib.sha256(content).hexdigest(),
                    size_bytes=len(content),
                    content=content,
                )
            )

        return results

    def read_blob(self, revision: str, path: str) -> SourceBlob:
        return self.read_blobs(revision, [path])[0]
