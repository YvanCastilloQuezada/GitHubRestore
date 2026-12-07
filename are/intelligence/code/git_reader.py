from __future__ import annotations

import hashlib
import os
import re
import math
import selectors
import subprocess
import tempfile
import time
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

    def __init__(
        self,
        repository: Path | str,
        timeout: int = 30,
        max_blob_bytes: int = 8 * 1024 * 1024,
        max_total_bytes: int = 16 * 1024 * 1024,
        max_tree_entries: int = 100_000,
        max_tree_bytes: int = 64 * 1024 * 1024,
    ):
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise GitReadError("Invalid Git command timeout")

        for name, value in (
            ("max_blob_bytes", max_blob_bytes),
            ("max_total_bytes", max_total_bytes),
            ("max_tree_entries", max_tree_entries),
            ("max_tree_bytes", max_tree_bytes),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise GitReadError(f"Invalid {name}")

        if max_blob_bytes > max_total_bytes:
            raise GitReadError("max_blob_bytes cannot exceed max_total_bytes")

        self.repository = Path(repository).expanduser().resolve()
        self.timeout = timeout
        self.max_blob_bytes = max_blob_bytes
        self.max_total_bytes = max_total_bytes
        self.max_tree_entries = max_tree_entries
        self.max_tree_bytes = max_tree_bytes
        self._git_env = os.environ.copy()
        self._git_env["GIT_NO_REPLACE_OBJECTS"] = "1"

        if not self.repository.exists():
            raise GitReadError(f"Repository does not exist: {self.repository}")

        result = self._run("rev-parse", "--git-dir")
        if not result:
            raise GitReadError("Path is not a Git repository")

        object_format = self._run("rev-parse", "--show-object-format")
        object_lengths = {"sha1": 40, "sha256": 64}
        if object_format not in object_lengths:
            raise GitReadError("Unsupported Git object format")

        self.object_format = object_format
        self._object_id_length = object_lengths[object_format]

    def _run(self, *args: str, raw: bool = False) -> bytes | str:
        try:
            process = subprocess.run(
                ["git", "-C", str(self.repository), *args],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=self.timeout,
                check=False,
                env=self._git_env,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitReadError(str(exc)) from exc

        if process.returncode != 0:
            message = process.stderr.decode("utf-8", "replace").strip()
            raise GitReadError(message or "Git command failed")

        if raw:
            return process.stdout

        try:
            return process.stdout.decode("utf-8", "strict").rstrip("\n")
        except UnicodeDecodeError as exc:
            raise GitReadError("Git returned non-UTF-8 output") from exc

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

        if (
            len(result) != self._object_id_length
            or re.fullmatch(r"[0-9a-f]+", result) is None
        ):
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
        return self._list_tree_commit(commit)

    def _list_tree_commit(self, commit: str) -> list[TreeEntry]:

        command = [
            "git",
            "-C",
            str(self.repository),
            "ls-tree",
            "-r",
            "-z",
            "--full-tree",
            commit,
        ]

        entries: list[TreeEntry] = []
        pending = bytearray()
        tree_bytes = 0
        max_record_bytes = 1024 * 1024
        deadline = time.monotonic() + self.timeout

        def parse_record(record: bytes) -> TreeEntry:
            try:
                metadata, path_bytes = record.split(b"\t", 1)
                mode, object_type, object_sha = (
                    metadata.decode("ascii").split(" ")
                )
                path = path_bytes.decode("utf-8", "surrogateescape")
            except (ValueError, UnicodeDecodeError) as exc:
                raise GitReadError("Invalid ls-tree record") from exc

            if not path or "\x00" in path:
                raise GitReadError("Invalid path in Git tree")

            if mode not in ("100644", "100755", "120000", "160000"):
                raise GitReadError(f"Unsupported Git tree mode: {mode}")

            if object_type not in ("blob", "commit", "tree"):
                raise GitReadError(f"Unsupported Git object type: {object_type}")

            if len(object_sha) not in (40, 64):
                raise GitReadError("Invalid Git object ID in tree")

            return TreeEntry(
                mode=mode,
                object_type=object_type,
                object_sha=object_sha,
                path=path,
            )

        try:
            with tempfile.TemporaryFile() as stderr_file:
                process = subprocess.Popen(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=stderr_file,
                    bufsize=0,
                    env=self._git_env,
                )

                if process.stdout is None:
                    process.kill()
                    process.wait()
                    raise GitReadError("Could not open Git tree output")

                selector = selectors.DefaultSelector()
                selector.register(process.stdout, selectors.EVENT_READ)

                try:
                    while True:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            raise GitReadError("Git tree listing timed out")

                        ready = selector.select(remaining)
                        if not ready:
                            raise GitReadError("Git tree listing timed out")

                        remaining_tree_bytes = self.max_tree_bytes - tree_bytes
                        chunk = os.read(
                            process.stdout.fileno(),
                            min(65536, remaining_tree_bytes + 1),
                        )

                        if not chunk:
                            selector.unregister(process.stdout)
                            break

                        tree_bytes += len(chunk)
                        if tree_bytes > self.max_tree_bytes:
                            raise GitReadError(
                                'Git tree exceeds maximum byte size '
                                f'({self.max_tree_bytes})'
                            )
                        pending.extend(chunk)

                        if len(pending) > max_record_bytes and b"\x00" not in pending:
                            raise GitReadError("Git tree record exceeds maximum size")

                        while True:
                            separator = pending.find(0)
                            if separator < 0:
                                if len(pending) > max_record_bytes:
                                    raise GitReadError(
                                        "Git tree record exceeds maximum size"
                                    )
                                break

                            if separator > max_record_bytes:
                                raise GitReadError(
                                    "Git tree record exceeds maximum size"
                                )

                            record = bytes(pending[:separator])
                            del pending[: separator + 1]

                            if not record:
                                continue

                            entries.append(parse_record(record))

                            if len(entries) > self.max_tree_entries:
                                raise GitReadError(
                                    "Git tree exceeds maximum entry count "
                                    f"({self.max_tree_entries})"
                                )

                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise GitReadError("Git tree listing timed out")

                    return_code = process.wait(timeout=remaining)

                finally:
                    selector.close()
                    process.stdout.close()

                if pending:
                    raise GitReadError("Incomplete Git tree record")

                if return_code != 0:
                    stderr_file.seek(0)
                    message = stderr_file.read().decode(
                        "utf-8", "replace"
                    ).strip()
                    raise GitReadError(message or "Git tree listing failed")

        except subprocess.TimeoutExpired as exc:
            process.kill()
            process.wait()
            raise GitReadError("Git tree listing timed out") from exc
        except GitReadError:
            if "process" in locals() and process.poll() is None:
                process.kill()
                process.wait()
            raise
        except OSError as exc:
            if "process" in locals() and process.poll() is None:
                process.kill()
                process.wait()
            raise GitReadError(str(exc)) from exc

        return entries


    def read_blobs(
        self,
        revision: str,
        paths: list[str],
        *,
        max_total_bytes: int | None = None,
    ) -> list[SourceBlob]:
        commit = self.resolve_commit(revision)
        return self.read_blobs_at_commit(
            commit, paths, max_total_bytes=max_total_bytes
        )

    def read_blobs_at_commit(
        self,
        commit: str,
        paths: list[str],
        *,
        max_total_bytes: int | None = None,
    ) -> list[SourceBlob]:
        """Read blobs from a full immutable commit object ID."""
        if (
            not isinstance(commit, str)
            or len(commit) != self._object_id_length
            or re.fullmatch(r"[0-9a-f]+", commit) is None
        ):
            raise GitReadError("A full lowercase commit object ID is required")
        return self._read_blobs_commit(
            commit, paths, max_total_bytes=max_total_bytes
        )

    def _read_blobs_commit(
        self,
        commit: str,
        paths: list[str],
        *,
        max_total_bytes: int | None = None,
    ) -> list[SourceBlob]:

        if max_total_bytes is not None and (
            isinstance(max_total_bytes, bool)
            or not isinstance(max_total_bytes, int)
            or max_total_bytes <= 0
        ):
            raise GitReadError("Invalid operation max_total_bytes")

        effective_total_bytes = (
            self.max_total_bytes
            if max_total_bytes is None
            else min(self.max_total_bytes, max_total_bytes)
        )

        if not isinstance(paths, list) or not paths:
            raise GitReadError("Source paths must be a non-empty list")

        if any(not isinstance(path, str) for path in paths):
            raise GitReadError("Source paths must be strings")

        if len(paths) != len(set(paths)):
            raise GitReadError("Duplicate source paths are not allowed")

        entries = self._list_tree_commit(commit)
        by_path = {entry.path: entry for entry in entries}

        results = []
        total_bytes = 0

        for requested_path in paths:
            path = self._validate_path(requested_path)
            entry = by_path.get(path)

            if entry is None:
                raise GitReadError(f"Missing file: {path}")

            if entry.object_type != "blob":
                raise GitReadError(f"Not a blob: {path}")

            if entry.mode == "120000":
                raise GitReadError(f"Symbolic links are not accepted: {path}")

            if entry.mode not in ("100644", "100755"):
                raise GitReadError(f"Unsupported Git file mode: {entry.mode}")

            size_output = self._run("cat-file", "-s", entry.object_sha)
            if not isinstance(size_output, str):
                raise GitReadError("Invalid Git blob size response")

            try:
                size = int(size_output)
            except ValueError as exc:
                raise GitReadError("Invalid Git blob size") from exc

            if size < 0 or size > self.max_blob_bytes:
                raise GitReadError(
                    f"Blob exceeds maximum size ({self.max_blob_bytes}): {path}"
                )

            total_bytes += size
            if total_bytes > effective_total_bytes:
                raise GitReadError(
                    "Selected blobs exceed maximum total size "
                    f"({effective_total_bytes})"
                )

            content = self._run(
                "cat-file", "blob", entry.object_sha, raw=True
            )
            if not isinstance(content, bytes):
                raise GitReadError("Invalid Git blob response")

            if len(content) != size:
                raise GitReadError(f"Git blob size mismatch: {path}")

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
