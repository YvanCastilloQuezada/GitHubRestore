import json
import os
import subprocess
from pathlib import Path

import pytest

from are.intelligence.code.git_reader import GitObjectReader
from are.intelligence.code.project import analyze_typescript_project


COMPILER = os.environ.get("ARE_TYPESCRIPT_PATH")

if not COMPILER:
    candidate = Path(
        "/home/arki/ARKI/canonical/sicl-web/node_modules/typescript"
    )
    if candidate.exists():
        COMPILER = str(candidate)

pytestmark = pytest.mark.skipif(
    not COMPILER,
    reason="TypeScript compiler not configured",
)


def git(repo, *args):
    subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


@pytest.fixture
def project_repo(tmp_path):
    repo = tmp_path / "project"
    repo.mkdir()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.email", "are-test@example.invalid")
    git(repo, "config", "user.name", "ARE Test")

    (repo / "kernel.ts").write_text(
        "export function translate(x: number) { return x + 1; }\n",
        encoding="utf-8",
    )
    (repo / "regeneration.ts").write_text(
        'import { translate as move } from "./kernel";\n'
        "export function regenerate(x: number) { return move(x); }\n",
        encoding="utf-8",
    )

    git(repo, "add", ".")
    git(repo, "commit", "-m", "project fixture")
    return repo


def test_resolves_internal_import(project_repo):
    reader = GitObjectReader(project_repo)
    result = analyze_typescript_project(
        reader,
        "HEAD",
        ["kernel.ts", "regeneration.ts"],
        COMPILER,
    )

    summary = result["dependency_summary"]

    assert summary["internal_imports_resolved"] == 1
    assert summary["external_or_unresolved_imports"] == 0
    assert summary["resolved"][0]["resolved_path"] == "kernel.ts"


def test_records_source_provenance(project_repo):
    reader = GitObjectReader(project_repo)
    result = analyze_typescript_project(
        reader,
        "HEAD",
        ["kernel.ts", "regeneration.ts"],
        COMPILER,
    )

    assert len(result["source_provenance"]) == 2
    assert all(
        len(item["content_sha256"]) == 64
        for item in result["source_provenance"]
    )


def test_records_commit_identity(project_repo):
    reader = GitObjectReader(project_repo)
    result = analyze_typescript_project(
        reader,
        "HEAD",
        ["kernel.ts", "regeneration.ts"],
        COMPILER,
    )

    assert result["commit"] == reader.resolve_commit("HEAD")


def test_project_is_no_green(project_repo):
    reader = GitObjectReader(project_repo)
    result = analyze_typescript_project(
        reader,
        "HEAD",
        ["kernel.ts", "regeneration.ts"],
        COMPILER,
    )

    assert result["production_readiness"] == "NO_GREEN"


def test_rejects_empty_file_selection(project_repo):
    reader = GitObjectReader(project_repo)

    with pytest.raises(ValueError):
        analyze_typescript_project(
            reader, "HEAD", [], COMPILER
        )


def test_support_file_resolves_import_without_becoming_selected(project_repo):
    reader = GitObjectReader(project_repo)

    result = analyze_typescript_project(
        reader,
        "HEAD",
        ["regeneration.ts"],
        COMPILER,
        support_paths=["kernel.ts"],
    )

    assert [item["path"] for item in result["files"]] == [
        "regeneration.ts"
    ]

    imported = result["files"][0]["imports"][0]
    assert imported["resolved_path"] == "kernel.ts"

    assert result["support_paths"] == ["kernel.ts"]
    assert len(result["support_provenance"]) == 1
    assert result["production_readiness"] == "NO_GREEN"


def test_support_provenance_uses_same_commit(project_repo):
    reader = GitObjectReader(project_repo)
    expected_commit = reader.resolve_commit("HEAD")

    result = analyze_typescript_project(
        reader,
        "HEAD",
        ["regeneration.ts"],
        COMPILER,
        support_paths=["kernel.ts"],
    )

    assert result["commit"] == expected_commit

    for item in (
        result["source_provenance"]
        + result["support_provenance"]
    ):
        assert item["commit"] == expected_commit
        assert len(item["blob_sha"]) == 40
        assert len(item["content_sha256"]) == 64


def test_support_file_count_limit_is_independent(project_repo):
    reader = GitObjectReader(project_repo)

    with pytest.raises(ValueError, match="Support file count"):
        analyze_typescript_project(
            reader,
            "HEAD",
            ["regeneration.ts"],
            COMPILER,
            max_files=1,
            max_support_files=1,
            support_paths=["kernel.ts", "missing.ts"],
        )


def test_selected_and_support_paths_cannot_overlap(project_repo):
    reader = GitObjectReader(project_repo)

    with pytest.raises(ValueError, match="overlap"):
        analyze_typescript_project(
            reader,
            "HEAD",
            ["kernel.ts", "regeneration.ts"],
            COMPILER,
            support_paths=["kernel.ts"],
        )


def test_support_byte_limit_is_independent(project_repo):
    reader = GitObjectReader(project_repo)

    with pytest.raises(ValueError):
        analyze_typescript_project(
            reader,
            "HEAD",
            ["regeneration.ts"],
            COMPILER,
            max_total_bytes=1024 * 1024,
            max_support_bytes=1,
            support_paths=["kernel.ts"],
        )


def test_dependency_summary_separates_selected_and_support_imports(
    project_repo,
):
    reader = GitObjectReader(project_repo)

    result = analyze_typescript_project(
        reader,
        "HEAD",
        ["regeneration.ts"],
        COMPILER,
        support_paths=["kernel.ts"],
    )

    summary = result["dependency_summary"]

    assert summary["internal_imports_resolved"] == 0
    assert summary["support_imports_resolved"] == 1
    assert summary["external_or_unresolved_imports"] == 0
    assert len(summary["selected_resolved"]) == 0
    assert len(summary["support_resolved"]) == 1
    assert len(summary["resolved"]) == 1


def test_resolves_paths_alias_from_virtual_project(project_repo):
    (project_repo / "src").mkdir()
    (project_repo / "src" / "kernel.ts").write_text(
        "export function translate(x: number) { return x + 1; }\n",
        encoding="utf-8",
    )
    (project_repo / "src" / "main.ts").write_text(
        'import { translate } from "@core/kernel";\n'
        "export function run(x: number) { return translate(x); }\n",
        encoding="utf-8",
    )
    git(project_repo, "add", ".")
    git(project_repo, "commit", "-m", "add paths alias fixture")

    result = analyze_typescript_project(
        GitObjectReader(project_repo),
        "HEAD",
        ["src/kernel.ts", "src/main.ts"],
        COMPILER,
        compiler_options={
            "paths": {"@core/*": ["src/*"]},
        },
    )

    summary = result["dependency_summary"]
    assert summary["internal_imports_resolved"] == 1
    assert summary["external_or_unresolved_imports"] == 0
    assert summary["resolved"][0]["resolved_path"] == "src/kernel.ts"


def test_resolves_paths_alias_to_support_file_without_selecting_it(project_repo):
    (project_repo / "src").mkdir()
    (project_repo / "src" / "kernel.ts").write_text(
        "export function translate(x: number) { return x + 1; }\n",
        encoding="utf-8",
    )
    (project_repo / "src" / "main.ts").write_text(
        'import { translate } from "@core/kernel";\n'
        "export function run(x: number) { return translate(x); }\n",
        encoding="utf-8",
    )
    git(project_repo, "add", ".")
    git(project_repo, "commit", "-m", "add paths support fixture")

    result = analyze_typescript_project(
        GitObjectReader(project_repo),
        "HEAD",
        ["src/main.ts"],
        COMPILER,
        support_paths=["src/kernel.ts"],
        compiler_options={
            "paths": {"@core/*": ["src/*"]},
        },
    )

    assert [item["path"] for item in result["files"]] == ["src/main.ts"]
    assert result["support_paths"] == ["src/kernel.ts"]

    summary = result["dependency_summary"]
    assert summary["internal_imports_resolved"] == 0
    assert summary["support_imports_resolved"] == 1
    assert summary["external_or_unresolved_imports"] == 0
    assert summary["support_resolved"][0]["resolved_path"] == "src/kernel.ts"


def test_does_not_resolve_uncommitted_physical_file(project_repo):
    (project_repo / "entry.ts").write_text(
        'import { hidden } from "./ghost";\n'
        "export function run() { return hidden(); }\n",
        encoding="utf-8",
    )
    git(project_repo, "add", "entry.ts")
    git(project_repo, "commit", "-m", "commit entry without ghost")

    # This file exists on disk but is absent from the analyzed Git commit.
    (project_repo / "ghost.ts").write_text(
        "export function hidden() { return 42; }\n",
        encoding="utf-8",
    )

    result = analyze_typescript_project(
        GitObjectReader(project_repo),
        "HEAD",
        ["entry.ts"],
        COMPILER,
    )

    imported = result["files"][0]["imports"][0]
    assert imported["resolved_path"] is None
    assert imported["external_or_unresolved"] is True

    summary = result["dependency_summary"]
    assert summary["internal_imports_resolved"] == 0
    assert summary["external_or_unresolved_imports"] == 1


def test_preserves_static_import_forms_and_type_modes(project_repo):
    (project_repo / "imports.ts").write_text(
        'import DefaultThing from "./default-module";\n'
        'import * as NamespaceThing from "./namespace-module";\n'
        'import "./side-effect";\n'
        'import type { Shape } from "./types";\n'
        'import { type Point, move as translate } from "./mixed";\n',
        encoding="utf-8",
    )
    git(project_repo, "add", "imports.ts")
    git(project_repo, "commit", "-m", "add static import forms fixture")

    result = analyze_typescript_project(
        GitObjectReader(project_repo),
        "HEAD",
        ["imports.ts"],
        COMPILER,
    )

    imports = result["files"][0]["imports"]
    by_module = {item["module"]: item for item in imports}

    assert by_module["./default-module"]["import_form"] == "DEFAULT"
    assert by_module["./default-module"]["imported_names"] == [{
        "imported": "default",
        "alias": "DefaultThing",
        "mode": "RUNTIME",
    }]

    assert by_module["./namespace-module"]["import_form"] == "NAMESPACE"
    assert by_module["./namespace-module"]["imported_names"][0] == {
        "imported": "*",
        "alias": "NamespaceThing",
        "mode": "RUNTIME",
    }

    assert by_module["./side-effect"]["import_form"] == "SIDE_EFFECT"
    assert by_module["./side-effect"]["import_mode"] == "RUNTIME"
    assert by_module["./side-effect"]["imported_names"] == []

    assert by_module["./types"]["import_mode"] == "TYPE_ONLY"
    assert by_module["./types"]["imported_names"][0]["mode"] == "TYPE_ONLY"

    mixed = by_module["./mixed"]
    assert mixed["import_form"] == "NAMED"
    assert mixed["import_mode"] == "MIXED"
    assert {item["imported"]: item["mode"] for item in mixed["imported_names"]} == {
        "Point": "TYPE_ONLY",
        "move": "RUNTIME",
    }

    summary_records = result["dependency_summary"]["unresolved"]
    summary_by_module = {item["module"]: item for item in summary_records}
    assert summary_by_module["./mixed"]["import_mode"] == "MIXED"
    assert summary_by_module["./mixed"]["imported_names"] == mixed["imported_names"]

def test_project_emits_structured_git_provenance(project_repo):
    reader = GitObjectReader(project_repo)
    result = analyze_typescript_project(
        reader,
        "HEAD",
        ["kernel.ts", "regeneration.ts"],
        COMPILER,
    )

    assert result["schema"] == "ARE_TYPESCRIPT_PROJECT_0.4"
    assert result["adapter_schema"] == "ARE_TYPESCRIPT_PROJECT_0.3"

    evidence = result["git_provenance"]
    assert evidence["schema"] == "ARE_GIT_PROJECT_PROVENANCE_0.1"
    assert evidence["status"] == "VERIFIED"
    assert evidence["commit"]["commit"] == result["commit"]
    assert evidence["commit"]["repository_identity"] == (
        evidence["repository_identity"]["identity_sha256"]
    )
    assert evidence["production_readiness"] == "NO_GREEN"


def test_sources_and_support_remain_pinned_when_head_moves(
    project_repo, monkeypatch
):
    reader = GitObjectReader(project_repo)
    original_commit = reader.resolve_commit("HEAD")

    (project_repo / "kernel.ts").write_text(
        "export function translate(x: number) { return x + 99; }\\n",
        encoding="utf-8",
    )
    git(project_repo, "add", "kernel.ts")
    git(project_repo, "commit", "-m", "move HEAD during project analysis")
    newer_commit = reader.resolve_commit("HEAD")

    git(project_repo, "update-ref", "HEAD", original_commit)

    original_read = reader.read_blobs_at_commit
    observed_commits = []

    def move_head_after_first_read(commit, paths, *, max_total_bytes=None):
        observed_commits.append(commit)
        blobs = original_read(
            commit,
            paths,
            max_total_bytes=max_total_bytes,
        )
        if len(observed_commits) == 1:
            git(project_repo, "update-ref", "HEAD", newer_commit)
        return blobs

    monkeypatch.setattr(
        reader,
        "read_blobs_at_commit",
        move_head_after_first_read,
    )

    result = analyze_typescript_project(
        reader,
        "HEAD",
        ["regeneration.ts"],
        COMPILER,
        support_paths=["kernel.ts"],
    )

    assert observed_commits == [original_commit, original_commit]
    assert result["commit"] == original_commit
    assert all(
        item["commit"] == original_commit
        for item in (
            result["source_provenance"] + result["support_provenance"]
        )
    )


def test_rejects_blob_with_mismatched_commit_provenance(
    project_repo, monkeypatch
):
    from dataclasses import replace
    from are.intelligence.code.project import ProjectAnalysisError

    reader = GitObjectReader(project_repo)
    original_read = reader.read_blobs_at_commit

    def corrupt_provenance(commit, paths, *, max_total_bytes=None):
        blobs = original_read(
            commit,
            paths,
            max_total_bytes=max_total_bytes,
        )
        return [replace(blobs[0], commit="0" * len(commit))]

    monkeypatch.setattr(
        reader,
        "read_blobs_at_commit",
        corrupt_provenance,
    )

    with pytest.raises(ProjectAnalysisError, match="Git commit mismatch"):
        analyze_typescript_project(
            reader,
            "HEAD",
            ["kernel.ts"],
            COMPILER,
        )
