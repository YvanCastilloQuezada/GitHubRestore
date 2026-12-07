import subprocess

import pytest

from are.copilot.tools import AREReadOnlyTools, AREToolError


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


@pytest.fixture
def repositories(tmp_path):
    authorized = tmp_path / "authorized"
    authorized.mkdir()

    repo = authorized / "repo"
    repo.mkdir()

    subprocess.run(["git", "init", "-b", "main", str(repo)], check=True,
                   capture_output=True)
    git(repo, "config", "user.name", "ARE Test")
    git(repo, "config", "user.email", "are-test@example.invalid")

    (repo / "README.md").write_text("ARE test repository\n", encoding="utf-8")
    git(repo, "add", "README.md")
    git(repo, "commit", "-m", "initial test commit")

    outside = tmp_path / "outside"
    outside.mkdir()

    outside_repo = outside / "private"
    outside_repo.mkdir()

    subprocess.run(["git", "init", "-b", "main", str(outside_repo)],
                   check=True, capture_output=True)

    return authorized, repo, outside_repo


def test_all_five_operations_work(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])

    results = [
        tools.invoke("list_repositories", {"max_depth": 3}),
        tools.invoke("repository_status", {"repository": str(repo)}),
        tools.invoke("list_branches", {"repository": str(repo)}),
        tools.invoke("recent_commits", {"repository": str(repo), "count": 5}),
        tools.invoke("list_worktrees", {"repository": str(repo)}),
    ]

    assert len(results) == 5
    assert all(item["mode"] == "READ_ONLY" for item in results)
    assert all(item["evidence_sha256"] for item in results)
    assert results[1]["data"]["clean"] is True
    assert results[2]["data"]["count"] >= 1
    assert results[3]["data"]["count_returned"] == 1
    assert results[4]["data"]["count"] == 1


def test_repository_outside_authorized_root_is_rejected(repositories):
    authorized, _, outside_repo = repositories
    tools = AREReadOnlyTools([authorized])

    with pytest.raises(AREToolError, match="outside authorized roots"):
        tools.invoke("repository_status", {"repository": str(outside_repo)})


def test_non_repository_path_is_rejected(repositories):
    authorized, _, _ = repositories
    tools = AREReadOnlyTools([authorized])

    with pytest.raises(AREToolError, match="not inside a Git repository"):
        tools.invoke("repository_status", {"repository": str(authorized)})


def test_unknown_tool_is_rejected(repositories):
    authorized, _, _ = repositories
    tools = AREReadOnlyTools([authorized])

    with pytest.raises(AREToolError, match="Unknown or unauthorized tool"):
        tools.invoke("execute_shell", {"command": "whoami"})


def test_unexpected_arguments_are_rejected(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])

    with pytest.raises(AREToolError, match="Unexpected arguments"):
        tools.invoke(
            "repository_status",
            {"repository": str(repo), "command": "git reset --hard"},
        )


def test_missing_arguments_are_rejected(repositories):
    authorized, _, _ = repositories
    tools = AREReadOnlyTools([authorized])

    with pytest.raises(AREToolError, match="Missing arguments"):
        tools.invoke("repository_status", {})


def test_invalid_commit_count_is_rejected(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])

    for count in (0, 101, True, "5"):
        with pytest.raises(AREToolError):
            tools.invoke(
                "recent_commits",
                {"repository": str(repo), "count": count},
            )


def test_external_symlink_is_rejected(repositories):
    authorized, _, outside_repo = repositories
    link = authorized / "external-link"
    link.symlink_to(outside_repo, target_is_directory=True)

    tools = AREReadOnlyTools([authorized])

    with pytest.raises(AREToolError, match="outside authorized roots"):
        tools.invoke("repository_status", {"repository": str(link)})


def test_queries_do_not_modify_repository(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])

    before = git(repo, "status", "--porcelain=v1")
    head_before = git(repo, "rev-parse", "HEAD")

    tools.invoke("repository_status", {"repository": str(repo)})
    tools.invoke("list_branches", {"repository": str(repo)})
    tools.invoke("recent_commits", {"repository": str(repo), "count": 5})
    tools.invoke("list_worktrees", {"repository": str(repo)})
    tools.invoke("list_repositories", {"max_depth": 3})

    after = git(repo, "status", "--porcelain=v1")
    head_after = git(repo, "rev-parse", "HEAD")

    assert after == before
    assert head_after == head_before
