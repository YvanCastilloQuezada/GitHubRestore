from pathlib import Path
import subprocess


def git(repo: Path, *args: str, timeout: int = 30) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=timeout,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "Git command failed")
    return proc.stdout.rstrip("\n")


def git_safe(repo: Path, *args: str):
    try:
        return git(repo, *args)
    except Exception:
        return None


def root_of(repo: Path):
    result = git_safe(repo, "rev-parse", "--show-toplevel")
    return Path(result).resolve() if result else None


def is_repo(path: Path):
    return (path / ".git").exists()


def list_branches(repo: Path):
    fmt = "%(refname:short)|%(objectname)|%(committerdate:iso8601-strict)|%(subject)"
    output = git(
        repo,
        "for-each-ref",
        "--format=" + fmt,
        "refs/heads",
        "refs/remotes",
    )
    branches = []

    for line in output.splitlines():
        parts = line.split("|", 3)
        if len(parts) != 4:
            continue

        ref, sha, date, subject = parts

        if ref.endswith("/HEAD"):
            continue

        if ref.startswith("refs/heads/"):
            ref = ref.replace("refs/heads/", "", 1)
            kind = "local"
        elif ref.startswith("refs/remotes/"):
            ref = ref.replace("refs/remotes/", "", 1)
            kind = "remote"
        else:
            kind = "unknown"

        branches.append({
            "ref": ref,
            "kind": kind,
            "sha": sha,
            "commit_date": date,
            "subject": subject,
        })

    return branches


def repository_status(repo: Path):
    output = git(repo, "status", "--porcelain=v1", "--branch")
    lines = output.splitlines()
    branch_line = lines[0] if lines else ""
    changes = []

    for line in lines[1:]:
        if len(line) >= 3:
            changes.append({
                "index_status": line[0],
                "worktree_status": line[1],
                "path": line[3:],
            })

    return {
        "branch_line": branch_line,
        "clean": len(changes) == 0,
        "changes": changes,
    }


def list_remotes(repo: Path):
    output = git(repo, "remote", "-v")
    remotes = {}

    for line in output.splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue

        name, url, direction = parts[0], parts[1], parts[2].strip("()")
        remotes.setdefault(name, {
            "name": name,
            "url": url,
            "directions": [],
        })

        if direction not in remotes[name]["directions"]:
            remotes[name]["directions"].append(direction)

    return list(remotes.values())


def list_worktrees(repo: Path):
    output = git(repo, "worktree", "list", "--porcelain")
    entries = []
    current = {}

    for line in output.splitlines():
        if line.startswith("worktree "):
            if current:
                entries.append(current)
            current = {"path": line[len("worktree "):]}
        elif line.startswith("HEAD "):
            current["head"] = line[len("HEAD "):]
        elif line.startswith("branch "):
            current["branch"] = line[len("branch "):].replace(
                "refs/heads/", "", 1
            )
        elif line.strip() == "detached":
            current["detached"] = True
        elif line.strip() == "prunable":
            current["prunable"] = True

    if current:
        entries.append(current)

    return entries


def list_stashes(repo: Path):
    output = git(repo, "stash", "list", "--format=%gd|%H|%ci|%s")
    entries = []

    for line in output.splitlines():
        parts = line.split("|", 3)
        if len(parts) == 4:
            entries.append({
                "selector": parts[0],
                "sha": parts[1],
                "date": parts[2],
                "subject": parts[3],
            })

    return entries


def recent_commits(repo: Path, count=40):
    fmt = "%H|%cI|%an|%s"
    output = git(repo, "log", "--all", f"-n{count}", "--format=" + fmt)
    entries = []

    for line in output.splitlines():
        parts = line.split("|", 3)
        if len(parts) == 4:
            entries.append({
                "sha": parts[0],
                "date": parts[1],
                "author": parts[2],
                "subject": parts[3],
            })

    return entries


def detect_default_branch(repo: Path):
    local = set(git(repo, "branch", "--format=%(refname:short)").splitlines())

    for candidate in ("main", "master"):
        if candidate in local:
            return candidate

    symbolic = git_safe(repo, "symbolic-ref", "refs/remotes/origin/HEAD")
    if symbolic:
        return symbolic.rsplit("/", 1)[-1]

    return None


def branch_merge_analysis(repo: Path, base: str):
    merged_output = git_safe(
        repo, "branch", "--merged", base, "--format=%(refname:short)"
    )
    all_output = git_safe(
        repo, "branch", "--format=%(refname:short)"
    )

    if merged_output is None or all_output is None:
        return {"base": base, "status": "unavailable"}

    merged = set(merged_output.splitlines())
    all_local = set(all_output.splitlines())

    return {
        "base": base,
        "merged_local": sorted(merged),
        "not_merged_local": sorted(all_local - merged),
    }
