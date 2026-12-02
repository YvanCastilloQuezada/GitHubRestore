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
def identity_repo(tmp_path):
    if not COMPILER.exists():
        pytest.skip("TypeScript compiler unavailable")

    repo = tmp_path / "identity"
    repo.mkdir()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.email", "are-test@example.invalid")
    git(repo, "config", "user.name", "ARE Test")

    (repo / "alpha.ts").write_text(
        """
export function build(x: number): number {
    return x + 1;
}
""",
        encoding="utf-8",
    )

    (repo / "beta.ts").write_text(
        """
export function build(x: string): string {
    return x + "!";
}
""",
        encoding="utf-8",
    )

    (repo / "overloads.ts").write_text(
        """
export function convert(x: number): number;
export function convert(x: string): string;
export function convert(x: number | string): number | string {
    return x;
}
""",
        encoding="utf-8",
    )

    (repo / "main.ts").write_text(
        """
import { build as buildNumber } from "./alpha";
import { build as buildString } from "./beta";
import { convert } from "./overloads";

export function run(): void {
    buildNumber(10);
    buildString("ARE");
    convert(10);
    convert("ARE");
}
""",
        encoding="utf-8",
    )

    git(repo, "add", ".")
    git(repo, "commit", "-m", "semantic identity fixture")
    return repo


@pytest.fixture
def graph(identity_repo):
    reader = GitObjectReader(identity_repo)
    project = analyze_typescript_project(
        reader,
        "HEAD",
        [
            "alpha.ts",
            "beta.ts",
            "overloads.ts",
            "main.ts",
        ],
        str(COMPILER),
    )
    return build_semantic_graph(project)


def test_homonymous_declarations_have_distinct_identity(graph):
    declarations = [
        node for node in graph["nodes"]
        if node["type"] == "DECLARATION"
        and node["name"] == "build"
    ]

    assert len(declarations) == 2
    assert len({n["declaration_id"] for n in declarations}) == 2
    assert len({n["id"] for n in declarations}) == 2


def test_homonymous_symbols_do_not_cross_link_calls(graph):
    nodes = {n["id"]: n for n in graph["nodes"]}

    calls = [
        e for e in graph["edges"]
        if e["type"] == "CALLS"
        and nodes[e["source"]]["callee"] in (
            "buildNumber",
            "buildString",
        )
    ]

    assert len(calls) == 2

    targets = {
        nodes[e["source"]]["callee"]: nodes[e["target"]]["path"]
        for e in calls
    }

    assert targets == {
        "buildNumber": "alpha.ts",
        "buildString": "beta.ts",
    }


def test_overloads_share_symbol_but_have_distinct_declarations(graph):
    declarations = [
        n for n in graph["nodes"]
        if n["type"] == "DECLARATION"
        and n["name"] == "convert"
    ]

    assert len(declarations) == 3
    assert len({n["symbol_id"] for n in declarations}) == 1
    assert len({n["declaration_id"] for n in declarations}) == 3


def test_overloaded_calls_select_concrete_declarations(graph):
    nodes = {n["id"]: n for n in graph["nodes"]}

    calls = [
        n for n in nodes.values()
        if n["type"] == "CALL_SITE"
        and n["callee"] == "convert"
    ]

    assert len(calls) == 2
    assert all(n["resolution"] == "RESOLVED" for n in calls)

    edges = [
        e for e in graph["edges"]
        if e["type"] == "CALLS"
        and nodes[e["source"]]["callee"] == "convert"
    ]

    assert len(edges) == 2
    assert len({e["target"] for e in edges}) == 2

    targets = [nodes[e["target"]] for e in edges]

    assert all(n["path"] == "overloads.ts" for n in targets)
    assert len({n["declaration_id"] for n in targets}) == 2


def test_every_confirmed_call_has_declaration_identity(graph):
    nodes = {n["id"]: n for n in graph["nodes"]}

    edges = [e for e in graph["edges"] if e["type"] == "CALLS"]

    for edge in edges:
        call = nodes[edge["source"]]
        target = nodes[edge["target"]]

        assert call["resolved_declaration_id"]
        assert call["resolved_declaration_id"] == target["declaration_id"]
        assert call["resolution"] == "RESOLVED"
