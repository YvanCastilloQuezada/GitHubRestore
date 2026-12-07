from __future__ import annotations

import hashlib
import json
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
        }

        allowed_arguments = {
            "list_repositories": {"max_depth"},
            "repository_status": {"repository"},
            "list_branches": {"repository"},
            "recent_commits": {"repository", "count"},
            "list_worktrees": {"repository"},
        }

        unexpected = set(arguments) - allowed_arguments[name]
        if unexpected:
            raise AREToolError(
                f"Unexpected arguments for {name}: {sorted(unexpected)}"
            )

        required = {
            "repository_status": {"repository"},
            "list_branches": {"repository"},
            "recent_commits": {"repository"},
            "list_worktrees": {"repository"},
        }.get(name, set())

        missing = required - set(arguments)
        if missing:
            raise AREToolError(
                f"Missing arguments for {name}: {sorted(missing)}"
            )

        return methods[name](**arguments)
