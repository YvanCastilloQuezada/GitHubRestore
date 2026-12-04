import subprocess
from pathlib import Path

import pytest

from are.intelligence.code.git_reader import GitObjectReader
from are.intelligence.code.project import analyze_typescript_project
from are.intelligence.code.semantic_graph import build_semantic_graph


COMPILER = Path(
    "/home/arki/ARKI/canonical/sicl-web/node_modules/typescript"
)


def git(repo, *args):
    subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


@pytest.fixture
def semantic_repo(tmp_path):
    if not COMPILER.exists():
        pytest.skip("TypeScript compiler unavailable")

    repo = tmp_path / "semantic"
    repo.mkdir()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.email", "are-test@example.invalid")
    git(repo, "config", "user.name", "ARE Test")

    (repo / "kernel.ts").write_text(
        "export function translate(x: number): number { return x + 1; }\n",
        encoding="utf-8",
    )

    (repo / "regeneration.ts").write_text(
        'import { translate as move } from "./kernel";\n'
        "export function regenerate(x: number): number {\n"
        "  return move(x);\n"
        "}\n",
        encoding="utf-8",
    )

    git(repo, "add", ".")
    git(repo, "commit", "-m", "semantic fixture")
    return repo


def analyze_project(repo):
    reader = GitObjectReader(repo)
    return analyze_typescript_project(
        reader,
        "HEAD",
        ["kernel.ts", "regeneration.ts"],
        str(COMPILER),
    )


def analyze(repo):
    return build_semantic_graph(analyze_project(repo))


def test_graph_has_expected_schema(semantic_repo):
    graph = analyze(semantic_repo)
    assert graph["schema"] == "ARE_CODE_SEMANTIC_GRAPH_0.2"


def test_graph_preserves_commit(semantic_repo):
    graph = analyze(semantic_repo)
    assert len(graph["commit"]) == 40


def test_import_edge_is_created(semantic_repo):
    graph = analyze(semantic_repo)
    assert any(e["type"] == "IMPORTS" for e in graph["edges"])


def test_call_is_linked_to_original_declaration(semantic_repo):
    graph = analyze(semantic_repo)

    call_edges = [
        edge for edge in graph["edges"]
        if edge["type"] == "CALLS"
    ]
    assert len(call_edges) == 1

    nodes = {node["id"]: node for node in graph["nodes"]}
    call = nodes[call_edges[0]["source"]]
    target = nodes[call_edges[0]["target"]]

    assert call["callee"] == "move"
    assert target["name"] == "translate"
    assert target["path"] == "kernel.ts"


def test_call_site_has_caller(semantic_repo):
    graph = analyze(semantic_repo)

    call_nodes = [
        node for node in graph["nodes"]
        if node["type"] == "CALL_SITE"
        and node["callee"] == "move"
    ]

    assert len(call_nodes) == 1
    assert call_nodes[0]["caller"] == "regenerate"


def test_production_is_not_green(semantic_repo):
    graph = analyze(semantic_repo)
    assert graph["production_readiness"] == "NO_GREEN"


def test_node_and_edge_ids_are_unique(semantic_repo):
    graph = analyze(semantic_repo)

    node_ids = [node["id"] for node in graph["nodes"]]
    edge_ids = [edge["id"] for edge in graph["edges"]]

    assert len(node_ids) == len(set(node_ids))
    assert len(edge_ids) == len(set(edge_ids))


def test_support_declarations_never_enter_semantic_graph(semantic_repo):
    reader = GitObjectReader(semantic_repo)

    project = analyze_typescript_project(
        reader,
        "HEAD",
        ["regeneration.ts"],
        str(COMPILER),
        support_paths=["kernel.ts"],
    )

    graph = build_semantic_graph(project)

    file_nodes = [
        node for node in graph["nodes"]
        if node["type"] == "FILE"
    ]

    declaration_nodes = [
        node for node in graph["nodes"]
        if node["type"] == "DECLARATION"
    ]

    assert [node["path"] for node in file_nodes] == [
        "regeneration.ts"
    ]

    assert all(
        node["path"] != "kernel.ts"
        for node in declaration_nodes
    )

    assert any(
        diagnostic["type"] == "IMPORT_RESOLVED_IN_SUPPORT"
        and diagnostic["support_path"] == "kernel.ts"
        for diagnostic in graph["diagnostics"]
    )


def test_calls_to_support_declarations_do_not_create_calls_edges(
    semantic_repo,
):
    reader = GitObjectReader(semantic_repo)

    project = analyze_typescript_project(
        reader,
        "HEAD",
        ["regeneration.ts"],
        str(COMPILER),
        support_paths=["kernel.ts"],
    )

    graph = build_semantic_graph(project)

    call_nodes = [
        node for node in graph["nodes"]
        if node["type"] == "CALL_SITE"
        and node["callee"] == "move"
    ]

    assert len(call_nodes) == 1

    call = call_nodes[0]

    assert call["resolved_declaration_id"] is not None
    assert call["resolution"] == "TARGET_NOT_IN_PROJECT"

    assert not any(
        edge["type"] == "CALLS"
        and edge["source"] == call["id"]
        for edge in graph["edges"]
    )

    assert any(
        diagnostic["type"] == "CALL_TARGET_NOT_RESOLVED"
        and diagnostic["status"] == "TARGET_NOT_IN_PROJECT"
        for diagnostic in graph["diagnostics"]
    )

    assert graph["production_readiness"] == "NO_GREEN"


def test_reexport_from_support_preserves_boundary(semantic_repo):
    (semantic_repo / "barrel.ts").write_text(
        'export { translate } from "./kernel";\n',
        encoding="utf-8",
    )

    git(semantic_repo, "add", "barrel.ts")
    git(semantic_repo, "commit", "-m", "add selected barrel")

    reader = GitObjectReader(semantic_repo)

    project = analyze_typescript_project(
        reader,
        "HEAD",
        ["barrel.ts"],
        str(COMPILER),
        support_paths=["kernel.ts"],
    )

    exported = project["files"][0]["exports"]

    assert exported
    assert any(
        item["resolution"] == "TARGET_NOT_IN_PROJECT"
        and item["target_declaration_id"] is None
        for item in exported
    )

    graph = build_semantic_graph(project)

    assert not any(
        node.get("path") == "kernel.ts"
        for node in graph["nodes"]
    )

    assert any(
        item["type"] == "EXPORT_TARGET_NOT_IN_PROJECT"
        for item in graph["diagnostics"]
    )


def test_import_edge_with_non_resolved_status_is_rejected():
    from are.intelligence.code.semantic_graph import validate_semantic_graph

    nodes = [
        {"id": "f:source", "type": "FILE"},
        {"id": "f:target", "type": "FILE"},
    ]
    edges = [{
        "id": "e:import",
        "type": "IMPORTS",
        "source": "f:source",
        "target": "f:target",
        "status": "PARTIAL",
        "evidence": {"module": "./target", "line": 3},
    }]

    with pytest.raises(ValueError, match="IMPORTS edge must have RESOLVED status"):
        validate_semantic_graph(nodes, edges)


def test_graph_preserves_verified_git_provenance(semantic_repo):
    project = analyze_project(semantic_repo)
    graph = build_semantic_graph(project)

    assert graph["git_provenance"] == project["git_provenance"]
    assert graph["git_provenance"]["status"] == "VERIFIED"
    assert graph["git_provenance"]["production_readiness"] == "NO_GREEN"
    assert (
        graph["git_provenance"]["commit"]["commit"]
        == graph["commit"]
    )


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        (
            lambda project: project.update(
                schema="ARE_TYPESCRIPT_PROJECT_0.3"
            ),
            "Unsupported TypeScript project schema",
        ),
        (
            lambda project: project.pop("git_provenance"),
            "Verified Git provenance is required",
        ),
        (
            lambda project: project["git_provenance"].update(
                status="UNVERIFIED"
            ),
            "not VERIFIED",
        ),
        (
            lambda project: project["git_provenance"].update(
                production_readiness="GREEN"
            ),
            "must remain NO_GREEN",
        ),
        (
            lambda project: project["git_provenance"]["commit"].update(
                commit="0" * 40
            ),
            "does not match project commit",
        ),
        (
            lambda project: project["git_provenance"]["commit"].update(
                repository_identity="0" * 64
            ),
            "repository identity mismatch",
        ),
        (
            lambda project: project["git_provenance"][
                "repository_identity"
            ].update(identity_sha256="invalid"),
            "Invalid Git repository identity hash",
        ),
        (
            lambda project: project["git_provenance"]["commit"].update(
                parents=["invalid"]
            ),
            "Invalid Git parent commit ID",
        ),
    ],
)
def test_graph_rejects_invalid_git_provenance(
    semantic_repo,
    mutation,
    message,
):
    from copy import deepcopy

    project = deepcopy(analyze_project(semantic_repo))
    mutation(project)

    with pytest.raises(ValueError, match=message):
        build_semantic_graph(project)


def test_graph_provenance_is_independent_from_project(semantic_repo):
    project = analyze_project(semantic_repo)
    graph = build_semantic_graph(project)

    project_provenance = project["git_provenance"]
    graph_provenance = graph["git_provenance"]

    # Top-level and nested structures must not be shared.
    assert graph_provenance is not project_provenance
    assert (
        graph_provenance["repository_identity"]
        is not project_provenance["repository_identity"]
    )
    assert (
        graph_provenance["commit"]
        is not project_provenance["commit"]
    )
    assert (
        graph_provenance["commit"]["parents"]
        is not project_provenance["commit"]["parents"]
    )

    assert graph_provenance["status"] == "VERIFIED"
    assert project_provenance["status"] == "VERIFIED"
    assert graph_provenance["production_readiness"] == "NO_GREEN"
    assert project_provenance["production_readiness"] == "NO_GREEN"

    # Mutating the graph must not mutate the source project.
    original_project_identity = (
        project_provenance["repository_identity"]["identity_sha256"]
    )
    graph_provenance["repository_identity"]["identity_sha256"] = "f" * 64

    assert (
        project_provenance["repository_identity"]["identity_sha256"]
        == original_project_identity
    )

    # Mutating the project must not mutate the already-built graph.
    original_graph_status = graph_provenance["status"]
    project_provenance["status"] = "TAMPERED"

    assert graph_provenance["status"] == original_graph_status

    original_graph_parents = list(graph_provenance["commit"]["parents"])
    project_provenance["commit"]["parents"].append("e" * 40)

    assert graph_provenance["commit"]["parents"] == original_graph_parents
    assert graph_provenance["status"] == "VERIFIED"
    assert graph_provenance["production_readiness"] == "NO_GREEN"
