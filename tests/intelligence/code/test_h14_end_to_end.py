import os
import subprocess
from pathlib import Path

import pytest

from are.intelligence.code.git_reader import GitObjectReader
from are.intelligence.code.project import analyze_typescript_project
from are.intelligence.code.semantic_graph import build_semantic_graph
from are.intelligence.code.genealogy import (
    compare_semantic_graphs,
    trace_semantic_genealogy,
)
from are.intelligence.code.capability_discovery import discover_capabilities
from are.intelligence.code.git_provenance import GitProvenanceValidator


COMPILER = os.environ.get(
    "ARE_TYPESCRIPT_PATH",
    "/home/arki/ARKI/canonical/sicl-web/node_modules/typescript",
)

pytestmark = pytest.mark.skipif(
    not (Path(COMPILER) / "lib" / "typescript.js").is_file()
    if Path(COMPILER).is_dir()
    else not Path(COMPILER).is_file(),
    reason="TypeScript compiler unavailable",
)


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ).stdout.strip()


def commit(repo, message):
    git(repo, "add", "-A")
    git(repo, "commit", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def analyze_revision(reader, revision):
    project = analyze_typescript_project(
        reader=reader,
        revision=revision,
        paths=["api.ts"],
        compiler_path=COMPILER,
        support_paths=["support.ts"],
    )
    return project, build_semantic_graph(project)


@pytest.fixture
def two_revision_repository(tmp_path):
    repo = tmp_path / "are-h14-integration"
    repo.mkdir()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.email", "are-test@example.invalid")
    git(repo, "config", "user.name", "ARE Integration Test")

    (repo / "support.ts").write_text(
        "export interface Shape {\n"
        "  value: number;\n"
        "}\n",
        encoding="utf-8",
    )

    (repo / "api.ts").write_text(
        'import type { Shape } from "./support";\n'
        "export function build(input: Shape): number {\n"
        "  return input.value + 1;\n"
        "}\n",
        encoding="utf-8",
    )

    commit_a = commit(repo, "H1.4 integration revision A")

    (repo / "api.ts").write_text(
        'import type { Shape } from "./support";\n'
        "export function build(input: Shape): number {\n"
        "  return input.value + 2;\n"
        "}\n",
        encoding="utf-8",
    )

    commit_b = commit(repo, "H1.4 integration revision B")

    return repo, commit_a, commit_b


def test_h14_real_git_to_capability_discovery(two_revision_repository):
    repo, commit_a, commit_b = two_revision_repository
    reader = GitObjectReader(repo)
    provenance_validator = GitProvenanceValidator(repo)

    assert commit_a != commit_b
    assert git(repo, "merge-base", commit_a, commit_b) == commit_a

    project_a, graph_a = analyze_revision(reader, commit_a)
    project_b, graph_b = analyze_revision(reader, commit_b)

    # Both analyses must preserve the actual Git commit identity.
    assert project_a["commit"] == commit_a
    assert project_b["commit"] == commit_b
    assert graph_a["commit"] == commit_a
    assert graph_b["commit"] == commit_b

    # The support file must resolve the import without becoming a selected file.
    assert project_b["support_paths"] == ["support.ts"]
    assert project_b["dependency_summary"]["support_imports_resolved"] == 1
    assert {
        node.get("path")
        for node in graph_b["nodes"]
        if node["type"] == "FILE"
    } == {"api.ts"}

    # The selected source must produce a real public export.
    exports = [
        edge for edge in graph_b["edges"]
        if edge["type"] == "EXPORTS"
    ]
    assert len(exports) == 1
    assert exports[0]["evidence"]["exported_name"] == "build"
    assert exports[0]["evidence"]["resolution"] == "RESOLVED"

    # Pairwise comparison and multiversion genealogy must agree on continuity.
    comparison = compare_semantic_graphs(
        graph_a, graph_b, provenance_validator=provenance_validator
    )
    assert comparison["summary"]["confirmed_matches"] == 1

    genealogy = trace_semantic_genealogy(
        [graph_a, graph_b], provenance_validator=provenance_validator
    )
    assert genealogy["commits"] == [commit_a, commit_b]
    assert genealogy["repository_identity"] == provenance_validator.identity.identity_sha256
    assert genealogy["git_sequence_provenance"]["status"] == "VALIDATED"
    assert genealogy["summary"]["versions"] == 2
    assert genealogy["summary"]["transitions"] == 1

    active = [
        item for item in genealogy["trajectories"]
        if item["status"] == "ACTIVE"
    ]
    assert len(active) == 1
    assert len(active[0]["observations"]) == 2

    # Discovery must consume the real graph and attach its actual genealogy.
    discovery = discover_capabilities(
        graph_b, genealogy, provenance_validator=provenance_validator
    )

    assert discovery["commit"] == commit_b
    assert discovery["git_provenance"] == graph_b["git_provenance"]
    assert len(discovery["candidates"]) == 1
    assert discovery["production_readiness"] == "NO_GREEN"

    candidate = discovery["candidates"][0]
    assert candidate["anchor"]["name"] == "build"
    assert candidate["genealogy"]["status"] == "AVAILABLE"

    build_member = next(
        member for member in candidate["members"]
        if member["name"] == "build"
    )
    assert build_member["lineage_id"] == active[0]["lineage_id"]
    assert build_member["lineage_status"] == "ACTIVE"

    # Repeated discovery must be deterministic.
    assert discover_capabilities(
        graph_b, genealogy, provenance_validator=provenance_validator
    ) == discovery

    # No stage may promote an unverified capability to production readiness.
    assert project_b["production_readiness"] == "NO_GREEN"
    assert graph_b["production_readiness"] == "NO_GREEN"
    assert genealogy["production_readiness"] == "NO_GREEN"
    assert candidate["production_readiness"] == "NO_GREEN"
