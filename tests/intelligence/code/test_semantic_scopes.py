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
def scoped_repo(tmp_path):
    if not COMPILER.exists():
        pytest.skip("TypeScript compiler unavailable")

    repo = tmp_path / "scoped"
    repo.mkdir()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.email", "are-test@example.invalid")
    git(repo, "config", "user.name", "ARE Test")

    (repo / "classes.ts").write_text(
        """
export class Alpha {
    build(): number { return 1; }
    run(): number { return this.build(); }
}

export class Beta {
    build(): number { return 2; }
    run(): number { return this.build(); }
}

function normalize(value: number): number {
    return value * 2;
}

export const transform = (value: number): number => {
    return normalize(value);
};
""",
        encoding="utf-8",
    )

    git(repo, "add", ".")
    git(repo, "commit", "-m", "scope identity fixture")
    return repo


def analyze(repo):
    reader = GitObjectReader(repo)
    project = analyze_typescript_project(
        reader,
        "HEAD",
        ["classes.ts"],
        str(COMPILER),
    )
    return build_semantic_graph(project)


def test_methods_have_distinct_qualified_names(scoped_repo):
    graph = analyze(scoped_repo)

    methods = [
        node for node in graph["nodes"]
        if node["type"] == "DECLARATION"
        and node["name"] == "build"
    ]

    qualified = {node["qualified_name"] for node in methods}

    assert qualified == {"Alpha.build", "Beta.build"}


def test_method_callers_preserve_class_scope(scoped_repo):
    graph = analyze(scoped_repo)

    calls = [
        node for node in graph["nodes"]
        if node["type"] == "CALL_SITE"
        and node["callee"] == "this.build"
    ]

    callers = {node["caller"] for node in calls}

    assert callers == {"Alpha.run", "Beta.run"}


def test_method_calls_resolve_to_correct_class(scoped_repo):
    graph = analyze(scoped_repo)
    nodes = {node["id"]: node for node in graph["nodes"]}

    call_edges = [
        edge for edge in graph["edges"]
        if edge["type"] == "CALLS"
        and nodes[edge["source"]]["callee"] == "this.build"
    ]

    assert len(call_edges) == 2

    targets = {
        nodes[edge["target"]]["qualified_name"]
        for edge in call_edges
    }

    assert targets == {"Alpha.build", "Beta.build"}


def test_arrow_function_has_named_scope(scoped_repo):
    graph = analyze(scoped_repo)

    calls = [
        node for node in graph["nodes"]
        if node["type"] == "CALL_SITE"
        and node["callee"] == "normalize"
    ]

    assert len(calls) == 1
    assert calls[0]["caller"] == "transform"


def test_arrow_function_is_declaration(scoped_repo):
    graph = analyze(scoped_repo)

    declarations = [
        node for node in graph["nodes"]
        if node["type"] == "DECLARATION"
        and node["name"] == "transform"
    ]

    assert len(declarations) == 1
    assert declarations[0]["kind"] == "function_variable"


def test_no_duplicate_node_ids(scoped_repo):
    graph = analyze(scoped_repo)
    ids = [node["id"] for node in graph["nodes"]]

    assert len(ids) == len(set(ids))
