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


def analyze(repo):
    reader = GitObjectReader(repo)
    project = analyze_typescript_project(
        reader,
        "HEAD",
        ["kernel.ts", "regeneration.ts"],
        str(COMPILER),
    )
    return build_semantic_graph(project)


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
