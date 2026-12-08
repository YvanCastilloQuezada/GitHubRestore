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


def test_new_read_only_capabilities_return_verified_evidence(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text(
        "def main():\n    return 1\n\nif __name__ == '__main__':\n    main()\n",
        encoding="utf-8",
    )
    (repo / "test_app.py").write_text("def test_main():\n    assert True\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text("[tool.pytest.ini_options]\n", encoding="utf-8")

    calls = [
        ("repository_overview", {"repository": str(repo)}),
        ("list_files", {"repository": str(repo), "pattern": "*.py"}),
        ("read_file", {"repository": str(repo), "path": "src/app.py"}),
        ("search_code", {"repository": str(repo), "query": "def main"}),
        ("detect_project_stack", {"repository": str(repo)}),
        ("find_entrypoints", {"repository": str(repo)}),
        ("git_list_tags", {"repository": str(repo)}),
        ("git_find_deleted_files", {"repository": str(repo)}),
        ("git_blame_file", {"repository": str(repo), "path": "README.md"}),
        ("list_tests", {"repository": str(repo)}),
        ("inspect_test_configuration", {"repository": str(repo)}),
    ]
    for name, args in calls:
        result = tools.invoke(name, args)
        assert result["operation"] == name
        assert result["mode"] == "READ_ONLY"
        assert result["evidence_status"] == "OBSERVED_LOCAL_STATE"
        assert len(result["evidence_sha256"]) == 64


def test_file_tools_reject_path_traversal_and_symlinks(repositories, tmp_path):
    authorized, repo, outside_repo = repositories
    tools = AREReadOnlyTools([authorized])
    secret = outside_repo / "secret.txt"
    secret.write_text("outside\n", encoding="utf-8")
    (repo / "escape.txt").symlink_to(secret)

    with pytest.raises(AREToolError, match="escapes|Symbolic-link"):
        tools.invoke("read_file", {"repository": str(repo), "path": "../outside/private/secret.txt"})
    with pytest.raises(AREToolError, match="Symbolic-link"):
        tools.invoke("read_file", {"repository": str(repo), "path": "escape.txt"})
    with pytest.raises(AREToolError, match="escapes|Symbolic-link"):
        tools.invoke("list_files", {"repository": str(repo), "path": "../outside"})


def test_read_file_is_bounded_and_rejects_binary(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])
    (repo / "large.txt").write_text("abcdefghij", encoding="utf-8")
    (repo / "binary.dat").write_bytes(b"a\x00b")

    result = tools.invoke("read_file", {
        "repository": str(repo), "path": "large.txt", "max_bytes": 4,
    })
    assert result["data"]["content"] == "abcd"
    assert result["data"]["truncated"] is True

    with pytest.raises(AREToolError, match="Binary"):
        tools.invoke("read_file", {"repository": str(repo), "path": "binary.dat"})


def test_find_entrypoints_marks_package_json_truncation(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])

    (repo / "package.json").write_text(
        '{"main":"index.js","bin":"cli.js","scripts":{"start":"node index.js"}}',
        encoding="utf-8",
    )

    result = tools.invoke("find_entrypoints", {
        "repository": str(repo),
        "max_results": 1,
    })

    assert result["data"]["count"] == 1
    assert result["data"]["entrypoints"][0]["kind"] == "package_json.main"
    assert result["data"]["truncated"] is True


def test_read_file_seeks_to_requested_line_before_byte_limit(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])

    (repo / "large-lines.txt").write_text(
        "".join(
            f"LINE_{number:03d}_ABCDEFGHIJKLMN\n"
            for number in range(1, 31)
        ),
        encoding="utf-8",
    )

    result = tools.invoke("read_file", {
        "repository": str(repo),
        "path": "large-lines.txt",
        "start_line": 10,
        "max_lines": 3,
        "max_bytes": 50,
    })

    data = result["data"]
    assert data["start_line"] == 10
    assert data["content"].startswith("LINE_010_ABCDEFGHIJKLMN")
    assert data["end_line"] >= 10
    assert data["bytes_read"] <= 50
    assert data["truncated"] is True


def test_tool_argument_contracts_reject_bool_as_integer(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])
    with pytest.raises(AREToolError, match="Invalid argument type"):
        tools.invoke("list_files", {
            "repository": str(repo), "max_results": True,
        })


def test_read_only_tool_set_has_twenty_names_and_dispatch_contracts(repositories):
    authorized, _, _ = repositories
    tools = AREReadOnlyTools([authorized])
    assert len(tools.TOOL_NAMES) == 20
    assert tools.TOOL_NAMES == set(tools.TOOL_ARGUMENT_CONTRACTS)


def test_cp09a_commit_details_and_history_include_deleted_path(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])
    (repo / "gone file.txt").write_text("temporary\n", encoding="utf-8")
    git(repo, "add", "gone file.txt")
    git(repo, "commit", "-m", "add temporary file")
    git(repo, "rm", "gone file.txt")
    git(repo, "commit", "-m", "delete temporary file")

    details = tools.invoke("git_commit_details", {
        "repository": str(repo), "revision": "HEAD"
    })
    assert details["data"]["commit"] == git(repo, "rev-parse", "HEAD")
    assert details["data"]["subject"] == "delete temporary file"
    assert details["data"]["stats"]["files_changed"] == 1

    history = tools.invoke("git_file_history", {
        "repository": str(repo), "path": "gone file.txt", "max_results": 10
    })
    assert history["data"]["count"] >= 2
    assert history["data"]["path"] == "gone file.txt"


def test_cp09a_revision_comparison_and_identical_diff(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])
    first = git(repo, "rev-parse", "HEAD")
    (repo / "README.md").write_text("changed\n", encoding="utf-8")
    git(repo, "commit", "-am", "change readme")
    second = git(repo, "rev-parse", "HEAD")

    comparison = tools.invoke("git_compare_revisions", {
        "repository": str(repo), "base": first, "target": second
    })
    assert comparison["data"]["relation"] == "BASE_ANCESTOR_OF_TARGET"
    assert comparison["data"]["commits_only_in_target"] == 1

    diff = tools.invoke("git_diff_files", {
        "repository": str(repo), "base": second, "target": second,
        "max_bytes": 4096
    })
    assert diff["data"]["diff"] == ""
    assert diff["data"]["identical_revisions"] is True
    assert diff["data"]["truncated"] is False


def test_cp09a_diff_is_bounded_and_path_is_literal(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])
    base = git(repo, "rev-parse", "HEAD")
    (repo / "file [x].txt").write_text("A" * 12000, encoding="utf-8")
    git(repo, "add", "file [x].txt")
    git(repo, "commit", "-m", "add large file")
    target = git(repo, "rev-parse", "HEAD")

    result = tools.invoke("git_diff_files", {
        "repository": str(repo), "base": base, "target": target,
        "path": "file [x].txt", "max_bytes": 2048
    })
    assert result["data"]["truncated"] is True
    assert result["data"]["bytes_returned"] <= 2048
    assert "file [x].txt" in result["data"]["diff"]


@pytest.mark.parametrize("bad_path", ["../outside", "/etc/passwd", ""])
def test_cp09a_rejects_unsafe_history_paths(repositories, bad_path):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])
    with pytest.raises(AREToolError):
        tools.invoke("git_file_history", {
            "repository": str(repo), "path": bad_path
        })


def test_cp09a_new_tool_contracts_reject_unknown_arguments(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])
    with pytest.raises(AREToolError, match="Unexpected arguments"):
        tools.invoke("git_commit_details", {
            "repository": str(repo), "revision": "HEAD", "shell": "true"
        })


def test_cp09b_diverged_revisions_without_common_ancestor(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])

    base = git(repo, "rev-parse", "HEAD")
    base_commit_count = len(git(repo, "rev-list", base).splitlines())

    tree = git(repo, "rev-parse", f"{base}^{{tree}}")
    target = git(repo, "commit-tree", tree, "-m", "independent root")

    comparison = tools.invoke("git_compare_revisions", {
        "repository": str(repo),
        "base": base,
        "target": target,
    })

    data = comparison["data"]

    assert data["relation"] == "DIVERGED"
    assert data["merge_base"] is None
    assert data["commits_only_in_base"] == base_commit_count
    assert data["commits_only_in_target"] == 1


def test_read_file_supports_cr_only_line_endings(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])

    (repo / "cr-only.txt").write_bytes(b"uno\rdos\rtres\r")

    result = tools.invoke("read_file", {
        "repository": str(repo),
        "path": "cr-only.txt",
        "start_line": 2,
        "max_lines": 3,
        "max_bytes": 200,
    })

    assert result["data"]["content"] == "dos\ntres"
    assert result["data"]["end_line"] == 3


def test_read_file_handles_cr_and_crlf_at_chunk_boundary(repositories):
    authorized, repo, _ = repositories
    tools = AREReadOnlyTools([authorized])

    (repo / "cr-boundary.txt").write_bytes(
        b"A" * 65535 + b"\rTARGET\r"
    )
    (repo / "crlf-boundary.txt").write_bytes(
        b"A" * 65535 + b"\r\nTARGET\r\n"
    )

    cr_result = tools.invoke("read_file", {
        "repository": str(repo),
        "path": "cr-boundary.txt",
        "start_line": 2,
        "max_lines": 2,
        "max_bytes": 200,
    })

    crlf_result = tools.invoke("read_file", {
        "repository": str(repo),
        "path": "crlf-boundary.txt",
        "start_line": 2,
        "max_lines": 2,
        "max_bytes": 200,
    })

    assert cr_result["data"]["content"] == "TARGET"
    assert crlf_result["data"]["content"] == "TARGET"
