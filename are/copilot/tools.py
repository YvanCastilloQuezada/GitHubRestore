from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import selectors
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from are.scanner import discover_working_trees
from are.git_utils import (
    is_repo,
    root_of,
    repository_status,
    list_branches,
    recent_commits,
    list_worktrees,
    git,
)


class AREToolError(RuntimeError):
    pass


class AREReadOnlyTools:
    """
    Adaptador de consulta de solo lectura para Copilot ARKI.

    Solo permite operar dentro de las raíces autorizadas explícitamente.
    No ejecuta comandos arbitrarios ni modifica repositorios.
    """

    TOOL_NAMES = {
        "list_repositories",
        "repository_status",
        "list_branches",
        "recent_commits",
        "list_worktrees",
        "repository_overview",
        "list_files",
        "read_file",
        "search_code",
        "detect_project_stack",
        "find_entrypoints",
        "git_list_tags",
        "git_find_deleted_files",
        "git_blame_file",
        "git_commit_details",
        "git_file_history",
        "git_compare_revisions",
        "git_diff_files",
        "list_tests",
        "inspect_test_configuration",
    }

    # Single source of truth for runtime validation and provider dispatch.
    TOOL_ARGUMENT_CONTRACTS = {
        "list_repositories": {
            "properties": {"max_depth": {"type": "integer", "minimum": 0, "maximum": 10}},
            "required": set(), "types": {"max_depth": int}, "bounds": {"max_depth": (0, 10)},
        },
        "repository_status": {"properties": {"repository": {"type": "string"}}, "required": {"repository"}, "types": {"repository": str}},
        "list_branches": {"properties": {"repository": {"type": "string"}}, "required": {"repository"}, "types": {"repository": str}},
        "recent_commits": {
            "properties": {"repository": {"type": "string"}, "count": {"type": "integer", "minimum": 1, "maximum": 100}},
            "required": {"repository"}, "types": {"repository": str, "count": int}, "bounds": {"count": (1, 100)},
        },
        "list_worktrees": {"properties": {"repository": {"type": "string"}}, "required": {"repository"}, "types": {"repository": str}},
        "repository_overview": {"properties": {"repository": {"type": "string"}}, "required": {"repository"}, "types": {"repository": str}},
        "list_files": {
            "properties": {"repository": {"type": "string"}, "path": {"type": "string"}, "pattern": {"type": "string"}, "max_results": {"type": "integer", "minimum": 1, "maximum": 500}},
            "required": {"repository"}, "types": {"repository": str, "path": str, "pattern": str, "max_results": int}, "bounds": {"max_results": (1, 500)},
        },
        "read_file": {
            "properties": {"repository": {"type": "string"}, "path": {"type": "string"}, "start_line": {"type": "integer", "minimum": 1}, "max_lines": {"type": "integer", "minimum": 1, "maximum": 500}, "max_bytes": {"type": "integer", "minimum": 1, "maximum": 200000}},
            "required": {"repository", "path"}, "types": {"repository": str, "path": str, "start_line": int, "max_lines": int, "max_bytes": int}, "bounds": {"start_line": (1, 100000000), "max_lines": (1, 500), "max_bytes": (1, 200000)},
        },
        "search_code": {
            "properties": {"repository": {"type": "string"}, "query": {"type": "string"}, "path": {"type": "string"}, "max_results": {"type": "integer", "minimum": 1, "maximum": 200}},
            "required": {"repository", "query"}, "types": {"repository": str, "query": str, "path": str, "max_results": int}, "bounds": {"max_results": (1, 200)},
        },
        "detect_project_stack": {"properties": {"repository": {"type": "string"}}, "required": {"repository"}, "types": {"repository": str}},
        "find_entrypoints": {"properties": {"repository": {"type": "string"}, "max_results": {"type": "integer", "minimum": 1, "maximum": 200}}, "required": {"repository"}, "types": {"repository": str, "max_results": int}, "bounds": {"max_results": (1, 200)}},
        "git_list_tags": {"properties": {"repository": {"type": "string"}, "max_results": {"type": "integer", "minimum": 1, "maximum": 500}}, "required": {"repository"}, "types": {"repository": str, "max_results": int}, "bounds": {"max_results": (1, 500)}},
        "git_find_deleted_files": {"properties": {"repository": {"type": "string"}, "count": {"type": "integer", "minimum": 1, "maximum": 100}, "path": {"type": "string"}}, "required": {"repository"}, "types": {"repository": str, "count": int, "path": str}, "bounds": {"count": (1, 100)}},
        "git_blame_file": {"properties": {"repository": {"type": "string"}, "path": {"type": "string"}, "start_line": {"type": "integer", "minimum": 1}, "end_line": {"type": "integer", "minimum": 1}}, "required": {"repository", "path"}, "types": {"repository": str, "path": str, "start_line": int, "end_line": int}, "bounds": {"start_line": (1, 100000000), "end_line": (1, 100000000)}},
        "git_commit_details": {
            "properties": {"repository": {"type": "string"}, "revision": {"type": "string"}},
            "required": {"repository", "revision"}, "types": {"repository": str, "revision": str},
        },
        "git_file_history": {
            "properties": {"repository": {"type": "string"}, "path": {"type": "string"}, "max_results": {"type": "integer", "minimum": 1, "maximum": 100}},
            "required": {"repository", "path"}, "types": {"repository": str, "path": str, "max_results": int}, "bounds": {"max_results": (1, 100)},
        },
        "git_compare_revisions": {
            "properties": {"repository": {"type": "string"}, "base": {"type": "string"}, "target": {"type": "string"}},
            "required": {"repository", "base", "target"}, "types": {"repository": str, "base": str, "target": str},
        },
        "git_diff_files": {
            "properties": {"repository": {"type": "string"}, "base": {"type": "string"}, "target": {"type": "string"}, "path": {"type": "string"}, "max_bytes": {"type": "integer", "minimum": 1024, "maximum": 200000}},
            "required": {"repository", "base", "target"}, "types": {"repository": str, "base": str, "target": str, "path": str, "max_bytes": int}, "bounds": {"max_bytes": (1024, 200000)},
        },
        "list_tests": {"properties": {"repository": {"type": "string"}, "max_results": {"type": "integer", "minimum": 1, "maximum": 500}}, "required": {"repository"}, "types": {"repository": str, "max_results": int}, "bounds": {"max_results": (1, 500)}},
        "inspect_test_configuration": {"properties": {"repository": {"type": "string"}}, "required": {"repository"}, "types": {"repository": str}},
    }

    def __init__(self, authorized_roots: list[str | Path]):
        if not authorized_roots:
            raise ValueError("At least one authorized root is required")

        roots = []
        for item in authorized_roots:
            path = Path(item).expanduser().resolve()
            if not path.exists() or not path.is_dir():
                raise ValueError(f"Authorized root is not a directory: {path}")
            roots.append(path)

        self.authorized_roots = tuple(dict.fromkeys(roots))

    def _is_authorized(self, path: Path) -> bool:
        resolved = path.expanduser().resolve()
        return any(
            resolved == root or root in resolved.parents
            for root in self.authorized_roots
        )

    def _repository(self, value: str | Path) -> Path:
        if not isinstance(value, (str, Path)) or not str(value).strip():
            raise AREToolError("A repository path is required")

        candidate = Path(value).expanduser().resolve()

        if not self._is_authorized(candidate):
            raise AREToolError("Repository path is outside authorized roots")

        if not candidate.exists():
            raise AREToolError("Repository path does not exist")

        repo_root = root_of(candidate)
        if repo_root is None:
            raise AREToolError("Path is not inside a Git repository")

        repo_root = repo_root.resolve()

        if not self._is_authorized(repo_root):
            raise AREToolError("Git repository root is outside authorized roots")

        if not is_repo(repo_root):
            raise AREToolError("Git repository validation failed")

        return repo_root

    @staticmethod
    def _evidence(operation: str, repository: str | None, data: Any,
                  limitations: list[str] | None = None) -> dict[str, Any]:
        payload = {
            "operation": operation,
            "repository": repository,
            "observed_at_utc": datetime.now(timezone.utc).isoformat(),
            "mode": "READ_ONLY",
            "data": data,
            "limitations": limitations or [],
        }

        canonical = json.dumps(
            payload,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")

        payload["evidence_sha256"] = hashlib.sha256(canonical).hexdigest()
        payload["evidence_status"] = "OBSERVED_LOCAL_STATE"
        return payload

    def list_repositories(self, max_depth: int = 5) -> dict[str, Any]:
        if not isinstance(max_depth, int) or isinstance(max_depth, bool):
            raise AREToolError("max_depth must be an integer")

        if max_depth < 0 or max_depth > 10:
            raise AREToolError("max_depth must be between 0 and 10")

        groups = discover_working_trees(
            [str(root) for root in self.authorized_roots],
            max_depth=max_depth,
        )

        repositories = []
        excluded_worktrees = 0

        for group in groups:
            authorized_paths = []

            for raw_path in group.get("paths", []):
                path = Path(raw_path).expanduser().resolve()

                if self._is_authorized(path):
                    authorized_paths.append(str(path))
                else:
                    excluded_worktrees += 1

            if authorized_paths:
                common_dir = group.get("common_dir")
                safe_common_dir = None

                if common_dir:
                    common_path = Path(common_dir).expanduser().resolve()
                    if self._is_authorized(common_path):
                        safe_common_dir = str(common_path)

                repositories.append({
                    "common_git_dir": safe_common_dir,
                    "paths": sorted(set(authorized_paths)),
                })

        return self._evidence(
            "list_repositories",
            None,
            {
                "repositories": repositories,
                "repository_group_count": len(repositories),
                "excluded_external_worktrees": excluded_worktrees,
                "authorized_roots": [str(p) for p in self.authorized_roots],
                "max_depth": max_depth,
            },
            [
                "Local filesystem and Git metadata only.",
                "No remote refresh was performed.",
                "External linked worktrees are excluded.",
            ],
        )

    def repository_status(self, repository: str) -> dict[str, Any]:
        repo = self._repository(repository)
        result = repository_status(repo)

        return self._evidence(
            "repository_status",
            str(repo),
            result,
            ["Reports the current local working-tree state."],
        )

    def list_branches(self, repository: str) -> dict[str, Any]:
        repo = self._repository(repository)
        result = list_branches(repo)

        return self._evidence(
            "list_branches",
            str(repo),
            {"branches": result, "count": len(result)},
            [
                "Includes locally stored branch and remote-tracking references.",
                "Does not contact remote Git servers.",
            ],
        )

    def recent_commits(self, repository: str, count: int = 20) -> dict[str, Any]:
        repo = self._repository(repository)

        if not isinstance(count, int) or isinstance(count, bool):
            raise AREToolError("count must be an integer")

        if count < 1 or count > 100:
            raise AREToolError("count must be between 1 and 100")

        result = recent_commits(repo, count=count)

        return self._evidence(
            "recent_commits",
            str(repo),
            {
                "commits": result,
                "count_returned": len(result),
                "requested_count": count,
                "history_is_exhaustive": False,
            },
            [
                "Reads commits reachable from local refs.",
                "Does not refresh remote refs.",
                "The result is a bounded sample, not a complete history.",
            ],
        )

    def list_worktrees(self, repository: str) -> dict[str, Any]:
        repo = self._repository(repository)
        raw_worktrees = list_worktrees(repo)

        included = []
        excluded = 0

        for worktree in raw_worktrees:
            path = Path(worktree["path"]).expanduser().resolve()

            if self._is_authorized(path):
                included.append({**worktree, "path": str(path)})
            else:
                excluded += 1

        return self._evidence(
            "list_worktrees",
            str(repo),
            {
                "worktrees": included,
                "count": len(included),
                "excluded_external_worktrees": excluded,
            },
            [
                "Only worktrees inside authorized roots are returned.",
                "No worktree is created, removed, or modified.",
            ],
        )


    @staticmethod
    def _run_git(repo: Path, *args: str, timeout: int = 20) -> str:
        try:
            proc = subprocess.run(
                ["git", "-C", str(repo), *args],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=timeout, check=False,
                env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"},
            )
        except subprocess.TimeoutExpired as exc:
            raise AREToolError("Git query timed out") from exc
        if proc.returncode:
            raise AREToolError(proc.stderr.strip()[:500] or "Git query failed")
        return proc.stdout

    @staticmethod
    def _run_git_bounded(repo: Path, max_bytes: int, *args: str, timeout: int = 30) -> tuple[str, bool, int]:
        """Read at most max_bytes + 1 from Git; terminate oversized output."""
        if not 1 <= max_bytes <= 200000:
            raise AREToolError("max_bytes must be between 1 and 200000")
        try:
            with tempfile.TemporaryFile() as error_file:
                proc = subprocess.Popen(
                    ["git", "-C", str(repo), *args],
                    stdout=subprocess.PIPE, stderr=error_file,
                    env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"},
                )
                raw = bytearray()
                truncated = False
                try:
                    with selectors.DefaultSelector() as selector:
                        selector.register(proc.stdout, selectors.EVENT_READ)
                        import time
                        deadline = time.monotonic() + timeout
                        while len(raw) <= max_bytes:
                            remaining = deadline - time.monotonic()
                            if remaining <= 0:
                                raise AREToolError("Git query timed out")
                            ready = selector.select(remaining)
                            if not ready:
                                raise AREToolError("Git query timed out")
                            chunk = os.read(proc.stdout.fileno(), min(65536, max_bytes + 1 - len(raw)))
                            if not chunk:
                                break
                            raw.extend(chunk)
                    if len(raw) > max_bytes:
                        truncated = True
                        proc.terminate()
                    try:
                        proc.wait(timeout=max(0.1, deadline - time.monotonic()))
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
                        if not truncated:
                            raise AREToolError("Git query timed out")
                except Exception:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait()
                    raise
                finally:
                    if proc.stdout:
                        proc.stdout.close()
                if truncated:
                    raw = raw[:max_bytes]
                elif proc.returncode:
                    error_file.seek(0)
                    message = error_file.read(500).decode("utf-8", "replace").strip()
                    raise AREToolError(message or "Git query failed")
                return bytes(raw).decode("utf-8", "replace"), truncated, len(raw)
        except OSError as exc:
            raise AREToolError("Git query could not be started") from exc

    @staticmethod
    def _resolve_commit(repo: Path, revision: str) -> str:
        if not isinstance(revision, str) or not revision.strip() or revision.startswith("-"):
            raise AREToolError("Invalid Git revision")
        resolved = AREReadOnlyTools._run_git(
            repo, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}"
        ).strip()
        if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", resolved):
            raise AREToolError("Git did not resolve revision to a full commit id")
        return resolved

    @staticmethod
    def _validate_git_path(path: str) -> str:
        if not isinstance(path, str) or not path.strip() or "\x00" in path:
            raise AREToolError("A relative Git path is required")
        candidate = Path(path)
        if candidate.is_absolute() or any(part == ".." for part in candidate.parts):
            raise AREToolError("Git path must remain repository-relative")
        normalized = candidate.as_posix()
        if normalized in {"", "."}:
            raise AREToolError("A specific repository-relative path is required")
        return normalized

    def _repo_file(self, repo: Path, raw_path: str) -> Path:
        if not isinstance(raw_path, str) or not raw_path.strip():
            raise AREToolError("A relative file path is required")
        lexical = repo / raw_path
        try:
            relative_parts = lexical.relative_to(repo).parts
        except ValueError as exc:
            raise AREToolError("File path escapes the authorized repository") from exc
        current = repo
        for part in relative_parts:
            if part in {"", ".", ".."}:
                if part == "..":
                    raise AREToolError("File path escapes the authorized repository")
                continue
            current = current / part
            if current.is_symlink():
                raise AREToolError("Symbolic-link path access is not allowed")
        candidate = lexical.resolve()
        if candidate != repo and repo not in candidate.parents:
            raise AREToolError("File path escapes the authorized repository")
        if not candidate.exists() or not candidate.is_file():
            raise AREToolError("File does not exist or is not a regular file")
        return candidate

    @staticmethod
    def _walk_files(repo: Path, subpath: str = "."):
        lexical = repo / subpath
        try:
            lexical.relative_to(repo)
        except ValueError as exc:
            raise AREToolError("Search path escapes the authorized repository") from exc
        current = repo
        for part in lexical.relative_to(repo).parts:
            if part == "..":
                raise AREToolError("Search path escapes the authorized repository")
            current = current / part
            if current.is_symlink():
                raise AREToolError("Symbolic-link search paths are not allowed")
        base = lexical.resolve()
        if base != repo and repo not in base.parents:
            raise AREToolError("Search path escapes the authorized repository")
        if not base.exists() or not base.is_dir():
            raise AREToolError("Search path is not a directory")
        ignored = {".git", ".venv", "venv", "node_modules", "__pycache__", ".mypy_cache", ".pytest_cache", ".ruff_cache", "dist", "build"}
        for current, dirs, files in os.walk(base, followlinks=False):
            dirs[:] = sorted(d for d in dirs if d not in ignored and not (Path(current) / d).is_symlink())
            for name in sorted(files):
                path = Path(current) / name
                if path.is_symlink():
                    continue
                if path.is_file():
                    yield path

    def repository_overview(self, repository: str) -> dict[str, Any]:
        repo = self._repository(repository)
        status = repository_status(repo)
        branches = list_branches(repo)
        commits = recent_commits(repo, count=10)
        worktrees = [w for w in list_worktrees(repo) if self._is_authorized(Path(w["path"]))]
        file_count = 0
        for _ in self._walk_files(repo):
            file_count += 1
            if file_count >= 100000:
                break
        data = {
            "repository": str(repo), "name": repo.name,
            "head": self._run_git(repo, "rev-parse", "HEAD").strip(),
            "status": status, "branches": branches, "branch_count": len(branches),
            "worktrees": worktrees, "worktree_count": len(worktrees),
            "tracked_and_unignored_file_count_lower_bound": file_count,
            "file_count_capped": file_count >= 100000,
            "recent_commits_sample": commits,
            "recent_commits_exhaustive": False,
        }
        return self._evidence("repository_overview", str(repo), data, [
            "Read-only local snapshot; no remote refresh.",
            "File count excludes ignored directories and is capped at 100000.",
            "Commit history is a sample of at most 10 commits.",
        ])

    def list_files(self, repository: str, path: str = ".", pattern: str = "*", max_results: int = 200) -> dict[str, Any]:
        repo = self._repository(repository)
        if not isinstance(pattern, str) or not pattern or len(pattern) > 200:
            raise AREToolError("pattern must be a non-empty glob of at most 200 characters")
        if not isinstance(max_results, int) or isinstance(max_results, bool) or not 1 <= max_results <= 500:
            raise AREToolError("max_results must be between 1 and 500")
        results, truncated = [], False
        for item in self._walk_files(repo, path):
            relative = item.relative_to(repo).as_posix()
            if fnmatch.fnmatch(item.name, pattern) or fnmatch.fnmatch(relative, pattern):
                if len(results) >= max_results:
                    truncated = True
                    break
                results.append({"path": relative, "size_bytes": item.stat().st_size})
        return self._evidence("list_files", str(repo), {
            "files": results, "count": len(results), "truncated": truncated,
            "search_path": path, "pattern": pattern, "max_results": max_results,
        }, ["Excludes common generated/dependency directories and symbolic links.", "Results are bounded."])

    def read_file(self, repository: str, path: str, start_line: int = 1, max_lines: int = 200, max_bytes: int = 50000) -> dict[str, Any]:
        repo = self._repository(repository)
        target = self._repo_file(repo, path)
        if not 1 <= start_line <= 100000000 or not 1 <= max_lines <= 500 or not 1 <= max_bytes <= 200000:
            raise AREToolError("Invalid read limits")

        with target.open("rb") as stream:
            found_start = start_line == 1

            if not found_start:
                separators_seen = 0
                absolute_position = 0
                pending_cr = False
                target_separator = start_line - 1

                while not found_start:
                    chunk = stream.read(65536)
                    if not chunk:
                        if pending_cr:
                            separators_seen += 1
                            if separators_seen == target_separator:
                                stream.seek(absolute_position)
                                found_start = True
                        break

                    for index, byte in enumerate(chunk):
                        current_position = absolute_position + index

                        if byte == 0:
                            raise AREToolError("Binary files are not supported")

                        if pending_cr:
                            if byte == 0x0A:
                                separators_seen += 1
                                next_line_position = current_position + 1
                                pending_cr = False

                                if separators_seen == target_separator:
                                    stream.seek(next_line_position)
                                    found_start = True
                                    break

                                continue

                            separators_seen += 1
                            next_line_position = current_position
                            pending_cr = False

                            if separators_seen == target_separator:
                                stream.seek(next_line_position)
                                found_start = True
                                break

                            # El byte actual pertenece a la nueva línea.
                            # Se procesa de nuevo sin incrementar el índice.

                        if byte == 0x0D:
                            pending_cr = True
                            continue

                        if byte == 0x0A:
                            separators_seen += 1
                            next_line_position = current_position + 1

                            if separators_seen == target_separator:
                                stream.seek(next_line_position)
                                found_start = True
                                break

                    absolute_position += len(chunk)

                    if found_start:
                        break

            raw = stream.read(max_bytes + 1) if found_start else b""

        if b"\x00" in raw:
            raise AREToolError("Binary files are not supported")

        byte_truncated = len(raw) > max_bytes
        if byte_truncated:
            raw = raw[:max_bytes]

        try:
            content = raw.decode(
                "utf-8",
                errors="replace" if byte_truncated else "strict",
            )
        except UnicodeDecodeError:
            raise AREToolError("File is not valid UTF-8 text")

        lines = content.splitlines()
        selected = lines[:max_lines]
        end_line = start_line + len(selected) - 1 if selected else start_line - 1

        return self._evidence("read_file", str(repo), {
            "path": target.relative_to(repo).as_posix(),
            "start_line": start_line,
            "end_line": end_line,
            "content": "\n".join(selected),
            "total_lines_in_read_buffer": len(lines),
            "truncated": byte_truncated or len(lines) > max_lines,
            "bytes_read": len(raw),
        }, [
            "Read-only UTF-8 text access; binary files are rejected.",
            "Output is bounded by byte and line limits.",
            "Line positioning scans the prefix incrementally without buffering the entire file.",
        ])

    def search_code(self, repository: str, query: str, path: str = ".", max_results: int = 100) -> dict[str, Any]:
        repo = self._repository(repository)
        if not isinstance(query, str) or not query.strip() or len(query) > 500:
            raise AREToolError("query must contain 1-500 characters")
        if not 1 <= max_results <= 200:
            raise AREToolError("max_results must be between 1 and 200")
        matches, truncated = [], False
        for item in self._walk_files(repo, path):
            try:
                if item.stat().st_size > 1_000_000:
                    continue
                raw = item.read_bytes()
                if b"\x00" in raw:
                    continue
                for number, line in enumerate(raw.decode("utf-8", "replace").splitlines(), 1):
                    if query.casefold() in line.casefold():
                        if len(matches) >= max_results:
                            truncated = True
                            break
                        matches.append({"path": item.relative_to(repo).as_posix(), "line": number, "text": line[:500]})
                if truncated:
                    break
            except OSError:
                continue
        return self._evidence("search_code", str(repo), {
            "query": query, "matches": matches, "count": len(matches),
            "truncated": truncated, "search_path": path, "max_results": max_results,
        }, ["Literal case-insensitive search; not regular-expression or semantic search.", "Files over 1 MB and binary files are skipped."])

    def detect_project_stack(self, repository: str) -> dict[str, Any]:
        repo = self._repository(repository)
        markers = {
            "python": ["pyproject.toml", "requirements.txt", "setup.py", "Pipfile"],
            "javascript": ["package.json", "jsconfig.json"],
            "typescript": ["tsconfig.json"],
            "rust": ["Cargo.toml"],
            "go": ["go.mod"],
            "java": ["pom.xml", "build.gradle", "build.gradle.kts"],
            "dotnet": ["*.csproj", "*.sln"],
            "ruby": ["Gemfile"],
            "php": ["composer.json"],
        }
        found = {}
        for ecosystem, names in markers.items():
            hits = []
            for name in names:
                if "*" in name:
                    hits.extend(p.relative_to(repo).as_posix() for p in repo.glob(name) if p.is_file())
                else:
                    candidate = repo / name
                    if candidate.is_file() and not candidate.is_symlink():
                        hits.append(name)
            if hits:
                found[ecosystem] = sorted(set(hits))
        return self._evidence("detect_project_stack", str(repo), {
            "ecosystems": found, "detected": sorted(found),
            "manifest_count": sum(len(v) for v in found.values()),
        }, ["Detection is based on root-level manifest/configuration markers; it does not inspect dependency resolution."])

    def find_entrypoints(self, repository: str, max_results: int = 100) -> dict[str, Any]:
        repo = self._repository(repository)
        if not 1 <= max_results <= 200:
            raise AREToolError("max_results must be between 1 and 200")

        patterns = (
            "if __name__ == '__main__'",
            'if __name__ == "__main__"',
            "def main(",
            "async def main(",
        )
        found = []
        truncated = False

        def add_result(item: dict[str, Any]) -> bool:
            nonlocal truncated
            if len(found) >= max_results:
                truncated = True
                return False
            found.append(item)
            return True

        package_json = repo / "package.json"
        if package_json.is_file() and not package_json.is_symlink():
            try:
                pkg = json.loads(package_json.read_text(encoding="utf-8"))
                for key in ("main", "bin", "scripts"):
                    if key in pkg and not add_result({
                        "path": "package.json",
                        "kind": f"package_json.{key}",
                        "value": pkg[key],
                    }):
                        break
            except (OSError, UnicodeError, json.JSONDecodeError):
                add_result({
                    "path": "package.json",
                    "kind": "parse_error",
                })

        if not truncated:
            for item in self._walk_files(repo):
                if item.suffix not in {".py", ".js", ".ts", ".tsx", ".jsx"}:
                    continue
                try:
                    if item.stat().st_size > 500_000:
                        continue
                    for number, line in enumerate(
                        item.read_text(
                            encoding="utf-8",
                            errors="replace",
                        ).splitlines(),
                        1,
                    ):
                        if any(token in line for token in patterns):
                            if not add_result({
                                "path": item.relative_to(repo).as_posix(),
                                "line": number,
                                "kind": "main_guard_or_function",
                                "text": line.strip()[:300],
                            }):
                                break
                    if truncated:
                        break
                except OSError:
                    continue

        return self._evidence("find_entrypoints", str(repo), {
            "entrypoints": found,
            "count": len(found),
            "truncated": truncated,
        }, [
            "Heuristic source scan; findings require manual confirmation and are not a complete call graph.",
            "The result limit applies across package metadata and source-code findings.",
        ])

    def git_list_tags(self, repository: str, max_results: int = 200) -> dict[str, Any]:
        repo = self._repository(repository)
        if not 1 <= max_results <= 500:
            raise AREToolError("max_results must be between 1 and 500")
        lines = self._run_git(repo, "for-each-ref", "--sort=-creatordate", "--format=%(refname:short)%00%(objectname)%00%(creatordate:iso8601-strict)", "refs/tags").splitlines()
        tags = []
        for line in lines:
            fields = line.split("\x00")
            if len(fields) >= 3:
                tags.append({"name": fields[0], "object": fields[1], "created_at": fields[2]})
        return self._evidence("git_list_tags", str(repo), {"tags": tags[:max_results], "count": min(len(tags), max_results), "truncated": len(tags) > max_results}, ["Reads local tag refs only; no remote access."])

    def git_find_deleted_files(self, repository: str, count: int = 20, path: str = ".") -> dict[str, Any]:
        repo = self._repository(repository)
        if not 1 <= count <= 100:
            raise AREToolError("count must be between 1 and 100")
        if path == ".":
            pathspec = []
        else:
            relative = self._validate_git_path(path)
            pathspec = ["--", f":(literal){relative}"]
        output = self._run_git(repo, "log", "--all", f"-n{count}", "--diff-filter=D", "--name-status", "--format=commit %H %cI %s", *pathspec)
        records, current = [], None
        for line in output.splitlines():
            if line.startswith("commit "):
                current = {"commit": line[7:], "deleted_files": []}
                records.append(current)
            elif line.startswith("D\t") and current is not None:
                current["deleted_files"].append(line[2:])
        records = [r for r in records if r["deleted_files"]]
        return self._evidence("git_find_deleted_files", str(repo), {
            "deletions": records, "commit_limit": count, "path_filter": path,
            "truncated_or_complete": "bounded_commit_sample",
        }, ["Reads deletion records reachable from local refs; does not inspect unreachable objects."])

    def git_blame_file(self, repository: str, path: str, start_line: int = 1, end_line: int = 200) -> dict[str, Any]:
        repo = self._repository(repository)
        target = self._repo_file(repo, path)
        if not 1 <= start_line <= end_line <= 100000000 or end_line - start_line > 499:
            raise AREToolError("Line range must be ordered and contain at most 500 lines")
        relative = target.relative_to(repo).as_posix()
        output = self._run_git(repo, "blame", "--line-porcelain", f"-L{start_line},{end_line}", "--", relative)
        entries = []
        current = {}
        for line in output.splitlines():
            if re.match(r"^[0-9a-f]{40,64} ", line):
                if current:
                    entries.append(current)
                parts = line.split()
                current = {"commit": parts[0], "original_line": int(parts[1]), "final_line": int(parts[2])}
            elif line.startswith("author "):
                current["author"] = line[7:]
            elif line.startswith("author-time "):
                current["author_time_unix"] = int(line[12:])
            elif line.startswith("summary "):
                current["summary"] = line[8:]
            elif line.startswith("\t"):
                current["source_line"] = line[1:500]
        if current:
            entries.append(current)
        return self._evidence("git_blame_file", str(repo), {
            "path": relative, "start_line": start_line, "end_line": end_line,
            "lines": entries, "count": len(entries),
        }, ["Git blame reports line attribution in the selected local revision; it does not prove authorship or intent."])

    def git_commit_details(self, repository: str, revision: str) -> dict[str, Any]:
        repo = self._repository(repository)
        commit = self._resolve_commit(repo, revision)
        raw = self._run_git(
            repo, "show", "-s",
            "--format=%H%x00%P%x00%an%x00%ae%x00%aI%x00%cn%x00%ce%x00%cI%x00%s%x00%B",
            commit,
        ).rstrip("\n")
        fields = raw.split("\x00", 9)
        if len(fields) != 10 or fields[0] != commit:
            raise AREToolError("Unable to parse commit metadata")
        stats = self._run_git(repo, "diff-tree", "--root", "--no-commit-id", "--numstat", "-r", commit)
        files = []
        additions = deletions = 0
        for line in stats.splitlines():
            parts = line.split("\t", 2)
            if len(parts) != 3:
                continue
            added = int(parts[0]) if parts[0].isdigit() else None
            removed = int(parts[1]) if parts[1].isdigit() else None
            if added is not None: additions += added
            if removed is not None: deletions += removed
            files.append({"additions": added, "deletions": removed, "path": parts[2], "binary": added is None or removed is None})
        data = {
            "commit": commit, "parents": fields[1].split() if fields[1] else [],
            "author": {"name": fields[2], "email": fields[3], "date": fields[4]},
            "committer": {"name": fields[5], "email": fields[6], "date": fields[7]},
            "subject": fields[8], "message": fields[9].strip(),
            "stats": {"files_changed": len(files), "additions": additions, "deletions": deletions, "files": files},
        }
        return self._evidence("git_commit_details", str(repo), data, [
            "Commit metadata and numstat are read from the local object database.",
            "Binary file line counts are unavailable and represented as null.",
        ])

    def git_file_history(self, repository: str, path: str, max_results: int = 30) -> dict[str, Any]:
        repo = self._repository(repository)
        relative = self._validate_git_path(path)
        if not 1 <= max_results <= 100:
            raise AREToolError("max_results must be between 1 and 100")
        output = self._run_git(
            repo, "log", "--all", "--follow", f"-n{max_results}",
            "--format=%H%x00%P%x00%an%x00%aI%x00%s", "--name-status", "--",
            f":(literal){relative}",
        )
        records = []
        current = None
        for line in output.splitlines():
            if not line:
                continue
            if re.match(r"^[0-9a-f]{40,64}\x00", line):
                fields = line.split("\x00", 4)
                current = {"commit": fields[0], "parents": fields[1].split() if fields[1] else [],
                           "author": fields[2], "date": fields[3], "subject": fields[4], "changes": []}
                records.append(current)
            elif current is not None:
                parts = line.split("\t")
                if len(parts) >= 2:
                    current["changes"].append({"status": parts[0], "paths": parts[1:]})
        return self._evidence("git_file_history", str(repo), {
            "path": relative, "commits": records, "count": len(records),
            "truncated": len(records) == max_results,
        }, [
            "History follows renames where Git can detect them and includes locally reachable refs only.",
            "The path is resolved from Git history; the file need not exist in the working tree.",
            "A count equal to max_results is conservatively marked potentially truncated.",
        ])

    def git_compare_revisions(self, repository: str, base: str, target: str) -> dict[str, Any]:
        repo = self._repository(repository)
        base_sha = self._resolve_commit(repo, base)
        target_sha = self._resolve_commit(repo, target)
        if base_sha == target_sha:
            relation = "IDENTICAL"
            merge_base = base_sha
        else:
            try:
                ancestor = subprocess.run(
                    ["git", "-C", str(repo), "merge-base", "--is-ancestor", base_sha, target_sha],
                    capture_output=True, text=True, timeout=20,
                    env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"},
                )
                reverse = subprocess.run(
                    ["git", "-C", str(repo), "merge-base", "--is-ancestor", target_sha, base_sha],
                    capture_output=True, text=True, timeout=20,
                    env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"},
                )
            except subprocess.TimeoutExpired as exc:
                raise AREToolError("Git ancestry comparison timed out") from exc
            if ancestor.returncode == 0:
                relation = "BASE_ANCESTOR_OF_TARGET"
            elif reverse.returncode == 0:
                relation = "TARGET_ANCESTOR_OF_BASE"
            elif ancestor.returncode == 1 and reverse.returncode == 1:
                relation = "DIVERGED"
            else:
                raise AREToolError("Git ancestry comparison failed")
            if relation == "DIVERGED":
                merge_base = None
            else:
                merge_base = self._run_git(
                    repo, "merge-base", base_sha, target_sha
                ).strip() or None
        counts = self._run_git(repo, "rev-list", "--left-right", "--count", f"{base_sha}...{target_sha}").strip().split()
        left, right = (int(counts[0]), int(counts[1])) if len(counts) == 2 else (None, None)
        return self._evidence("git_compare_revisions", str(repo), {
            "base": base_sha, "target": target_sha, "relation": relation,
            "merge_base": merge_base, "commits_only_in_base": left, "commits_only_in_target": right,
        }, ["Revision identifiers are resolved to full local commit ids before comparison."])

    def git_diff_files(self, repository: str, base: str, target: str,
                       path: str = "", max_bytes: int = 50000) -> dict[str, Any]:
        repo = self._repository(repository)
        if not 1024 <= max_bytes <= 200000:
            raise AREToolError("max_bytes must be between 1024 and 200000")
        base_sha = self._resolve_commit(repo, base)
        target_sha = self._resolve_commit(repo, target)
        args = ["diff", "--no-ext-diff", "--no-color", "--no-renames", "--no-textconv",
                "--unified=3", base_sha, target_sha]
        relative = None
        if path:
            relative = self._validate_git_path(path)
            args.extend(["--", f":(literal){relative}"])
        else:
            args.append("--")
        diff_text, truncated, raw_bytes_read = self._run_git_bounded(repo, max_bytes, *args)
        return self._evidence("git_diff_files", str(repo), {
            "base": base_sha, "target": target_sha, "path": relative,
            "diff": diff_text, "bytes_returned": raw_bytes_read,
            "max_bytes": max_bytes, "truncated": truncated,
            "identical_revisions": base_sha == target_sha,
        }, [
            "Diff output is bounded while being read; oversized Git output is terminated rather than fully buffered.",
            "External diff drivers and text conversion are disabled.",
            "Rename detection is disabled to keep path-level changes explicit as delete/add records.",
            "Binary patches are not requested; Git emits binary-file notices where applicable.",
        ])

    def list_tests(self, repository: str, max_results: int = 300) -> dict[str, Any]:
        repo = self._repository(repository)
        if not 1 <= max_results <= 500:
            raise AREToolError("max_results must be between 1 and 500")
        names = {"pytest.ini", "tox.ini", "pyproject.toml", "package.json", "Cargo.toml"}
        tests, truncated = [], False
        for item in self._walk_files(repo):
            rel = item.relative_to(repo).as_posix()
            is_test = item.name.startswith("test_") or item.name.endswith(("_test.py", ".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx", ".test.js", ".spec.js"))
            if is_test or (item.name in names and ("test" in rel.lower() or item.name in {"pytest.ini", "tox.ini"})):
                if len(tests) >= max_results:
                    truncated = True
                    break
                tests.append({"path": rel, "kind": "test_file" if is_test else "test_configuration"})
        return self._evidence("list_tests", str(repo), {
            "items": tests, "count": len(tests), "truncated": truncated,
        }, ["Static file discovery only; no tests were collected or executed."])

    def inspect_test_configuration(self, repository: str) -> dict[str, Any]:
        repo = self._repository(repository)
        candidates = ["pytest.ini", "tox.ini", "pyproject.toml", "setup.cfg", "conftest.py", "package.json", "vitest.config.ts", "vitest.config.js", "jest.config.js", "jest.config.ts"]
        found = []
        for name in candidates:
            target = repo / name
            if target.is_file() and not target.is_symlink():
                size = target.stat().st_size
                if size > 100_000:
                    found.append({"path": name, "status": "skipped_size_limit", "size_bytes": size})
                    continue
                try:
                    content = target.read_text(encoding="utf-8")
                except (OSError, UnicodeError):
                    found.append({"path": name, "status": "unreadable"})
                    continue
                found.append({"path": name, "size_bytes": size, "content": content[:20000], "truncated": len(content) > 20000})
        return self._evidence("inspect_test_configuration", str(repo), {
            "configurations": found, "count": len(found),
        }, ["Configuration files are read as text; no test runner or project code is executed."])

    def invoke(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name not in self.TOOL_NAMES:
            raise AREToolError(f"Unknown or unauthorized tool: {name}")

        if not isinstance(arguments, dict):
            raise AREToolError("Tool arguments must be an object")

        methods = {
            "list_repositories": self.list_repositories,
            "repository_status": self.repository_status,
            "list_branches": self.list_branches,
            "recent_commits": self.recent_commits,
            "list_worktrees": self.list_worktrees,
            "repository_overview": self.repository_overview,
            "list_files": self.list_files,
            "read_file": self.read_file,
            "search_code": self.search_code,
            "detect_project_stack": self.detect_project_stack,
            "find_entrypoints": self.find_entrypoints,
            "git_list_tags": self.git_list_tags,
            "git_find_deleted_files": self.git_find_deleted_files,
            "git_blame_file": self.git_blame_file,
            "git_commit_details": self.git_commit_details,
            "git_file_history": self.git_file_history,
            "git_compare_revisions": self.git_compare_revisions,
            "git_diff_files": self.git_diff_files,
            "list_tests": self.list_tests,
            "inspect_test_configuration": self.inspect_test_configuration,
        }
        contract = self.TOOL_ARGUMENT_CONTRACTS[name]
        allowed_arguments = set(contract["properties"])

        unexpected = set(arguments) - allowed_arguments
        if unexpected:
            raise AREToolError(
                f"Unexpected arguments for {name}: {sorted(unexpected)}"
            )

        required = contract["required"]

        missing = required - set(arguments)
        if missing:
            raise AREToolError(
                f"Missing arguments for {name}: {sorted(missing)}"
            )

        for field, expected_type in contract["types"].items():
            if field not in arguments:
                continue
            value = arguments[field]
            valid = (
                isinstance(value, int) and not isinstance(value, bool)
                if expected_type is int else isinstance(value, expected_type)
            )
            if not valid:
                raise AREToolError(f"Invalid argument type: {field}")
            if expected_type is str and not value.strip():
                raise AREToolError(f"Argument cannot be empty: {field}")

        for field, (minimum, maximum) in contract.get("bounds", {}).items():
            if field in arguments and not minimum <= arguments[field] <= maximum:
                raise AREToolError(f"Argument out of range: {field}")

        return methods[name](**arguments)
