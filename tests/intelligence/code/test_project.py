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
