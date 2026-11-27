from pathlib import Path
import os
import json
import hashlib
from datetime import datetime, timezone

from .git_utils import (
    root_of,
    is_repo,
    list_branches,
    repository_status,
    list_remotes,
    list_worktrees,
    list_stashes,
    recent_commits,
    detect_default_branch,
    branch_merge_analysis,
)

SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".cache",
    "dist",
    "build",
}


def fingerprint(obj):
    raw = json.dumps(
        obj,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def discover_repositories(roots, max_depth=5):
    found = set()

    for root in roots:
        root = Path(root).expanduser().resolve()

        if not root.exists():
            print(f"[WARN] Root does not exist: {root}")
            continue

        if is_repo(root):
            resolved = root_of(root)
            if resolved:
                found.add(resolved)
            continue

        for current, dirs, files in os.walk(root):
            current_path = Path(current)

            try:
                depth = len(current_path.relative_to(root).parts)
            except ValueError:
                depth = max_depth

            dirs[:] = [
                d for d in dirs
                if d not in SKIP_DIRS and depth < max_depth
            ]

            if ".git" in dirs or ".git" in files:
                resolved = root_of(current_path)
                if resolved:
                    found.add(resolved)
                dirs[:] = []

    return sorted(found)


def scan_one(repo):
    default_branch = detect_default_branch(repo)

    record = {
        "path": str(repo),
        "name": repo.name,
        "scan_status": "ok",
        "default_branch": default_branch,
        "branches": list_branches(repo),
        "status": repository_status(repo),
        "remotes": list_remotes(repo),
        "worktrees": list_worktrees(repo),
        "stashes": list_stashes(repo),
        "merged_branch_analysis": (
            branch_merge_analysis(repo, default_branch)
            if default_branch else {"status": "no_default_branch"}
        ),
        "recent_commits_all_refs": recent_commits(repo, 40),
    }

    record["repository_fingerprint_sha256"] = fingerprint(record)
    return record


def scan(roots, max_depth=5):
    repositories = discover_repositories(roots, max_depth)
    records = []

    for repo in repositories:
        print(f"[SCAN] {repo}")
        try:
            records.append(scan_one(repo))
        except Exception as exc:
            records.append({
                "path": str(repo),
                "name": repo.name,
                "scan_status": "error",
                "error": f"{type(exc).__name__}: {exc}",
            })

    inventory = {
        "schema": "are.source_inventory.v1",
        "engine": "ARKI Recovery Engine",
        "engine_version": "0.1.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "READ_ONLY",
        "roots": [str(Path(p).expanduser().resolve()) for p in roots],
        "repository_count": len(records),
        "repositories": records,
    }

    # Fingerprint deliberately excludes the generated timestamp.
    stable = dict(inventory)
    stable.pop("generated_at_utc", None)
    inventory["inventory_fingerprint_sha256"] = fingerprint(stable)

    return inventory
