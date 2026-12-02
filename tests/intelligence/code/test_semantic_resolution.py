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
def resolution_repo(tmp_path):
    if not COMPILER.exists():
        pytest.skip("TypeScript compiler unavailable")

    repo = tmp_path / "resolution"
    repo.mkdir()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.email", "are-test@example.invalid")
    git(repo, "config", "user.name", "ARE Test")

    files = {
        "core.ts": """
export function build(value: number): number {
    return value + 1;
}
""",
        "barrel-one.ts": """
export { build } from "./core";
""",
        "barrel-two.ts": """
export { build as make } from "./barrel-one";
""",
        "consumer.ts": """
import { make } from "./barrel-two";

export function consume(value: number): number {
    return make(value);
}
""",
        "base.ts": """
export class Base {
    build(value: number): number {
        return value + 1;
    }
}
""",
        "child.ts": """
import { Base } from "./base";

export class Child extends Base {
    override build(value: number): number {
        return value + 2;
    }

    run(value: number): number {
        return this.build(value);
    }

    runBase(value: number): number {
        return super.build(value);
    }
}
""",
        "dynamic.ts": """
type Operation = (value: number) => number;

declare const first: Operation;
declare const second: Operation;
declare const chooseFirst: boolean;

const operation: Operation = chooseFirst ? first : second;

export function execute(value: number): number {
    return operation(value);
}
""",
    }

    for name, content in files.items():
        (repo / name).write_text(content, encoding="utf-8")

    git(repo, "add", ".")
    git(repo, "commit", "-m", "semantic resolution fixture")
    return repo


@pytest.fixture
def project(resolution_repo):
    reader = GitObjectReader(resolution_repo)

    return analyze_typescript_project(
        reader,
        "HEAD",
        [
            "core.ts",
            "barrel-one.ts",
            "barrel-two.ts",
            "consumer.ts",
            "base.ts",
            "child.ts",
            "dynamic.ts",
        ],
        str(COMPILER),
    )


@pytest.fixture
def graph(project):
    return build_semantic_graph(project)


def call_nodes(graph, callee):
    return [
        node for node in graph["nodes"]
        if node["type"] == "CALL_SITE"
        and node["callee"] == callee
    ]


def call_edges(graph):
    return [
        edge for edge in graph["edges"]
        if edge["type"] == "CALLS"
    ]


def test_chained_reexport_resolves_to_original_declaration(graph):
    nodes = {node["id"]: node for node in graph["nodes"]}

    calls = call_nodes(graph, "make")
    assert len(calls) == 1

    call = calls[0]
    assert call["resolution"] == "RESOLVED"

    edges = [
        edge for edge in call_edges(graph)
        if edge["source"] == call["id"]
    ]

    assert len(edges) == 1

    target = nodes[edges[0]["target"]]

    assert target["name"] == "build"
    assert target["path"] == "core.ts"
    assert target["declaration_id"] == call["resolved_declaration_id"]


def test_overridden_method_resolves_to_child_declaration(graph):
    nodes = {node["id"]: node for node in graph["nodes"]}

    calls = call_nodes(graph, "this.build")
    child_run = [
        call for call in calls
        if call["caller"] == "Child.run"
    ]

    assert len(child_run) == 1

    edges = [
        edge for edge in call_edges(graph)
        if edge["source"] == child_run[0]["id"]
    ]

    assert len(edges) == 1

    target = nodes[edges[0]["target"]]

    assert target["path"] == "child.ts"
    assert target["qualified_name"] == "Child.build"


def test_super_call_resolves_to_base_declaration(graph):
    nodes = {node["id"]: node for node in graph["nodes"]}

    calls = call_nodes(graph, "super.build")
    assert len(calls) == 1
    assert calls[0]["caller"] == "Child.runBase"

    edges = [
        edge for edge in call_edges(graph)
        if edge["source"] == calls[0]["id"]
    ]

    assert len(edges) == 1

    target = nodes[edges[0]["target"]]

    assert target["path"] == "base.ts"
    assert target["qualified_name"] == "Base.build"


def test_dynamic_function_call_does_not_invent_target(graph):
    nodes = {node["id"]: node for node in graph["nodes"]}

    calls = call_nodes(graph, "operation")
    assert len(calls) == 1

    call = calls[0]

    edges = [
        edge for edge in call_edges(graph)
        if edge["source"] == call["id"]
    ]

    assert edges == []

    assert call["resolution"] != "RESOLVED"


def test_every_calls_edge_has_exact_declaration_identity(graph):
    nodes = {node["id"]: node for node in graph["nodes"]}

    for edge in call_edges(graph):
        call = nodes[edge["source"]]
        target = nodes[edge["target"]]

        assert call["resolved_declaration_id"]
        assert call["resolved_declaration_id"] == target["declaration_id"]
        assert call["resolution"] == "RESOLVED"


def test_call_edges_never_target_call_sites(graph):
    nodes = {node["id"]: node for node in graph["nodes"]}

    for edge in call_edges(graph):
        assert nodes[edge["source"]]["type"] == "CALL_SITE"
        assert nodes[edge["target"]]["type"] == "DECLARATION"
