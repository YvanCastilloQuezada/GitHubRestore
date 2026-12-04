import subprocess
from pathlib import Path

import pytest

from are.intelligence.code.git_reader import GitObjectReader
from are.intelligence.code.project import analyze_typescript_project
from are.intelligence.code.semantic_graph import build_semantic_graph


COMPILER = Path(
    "/home/arki/ARKI/canonical/sicl-web/node_modules/typescript"
)


def _git(repo, *args):
    subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


@pytest.fixture
def export_graph(tmp_path):
    if not COMPILER.exists():
        pytest.skip("TypeScript compiler unavailable")

    repo = tmp_path / "exports"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "are-test@example.invalid")
    _git(repo, "config", "user.name", "ARE Test")

    (repo / "kernel.ts").write_text(
        """
export function build(x: number): number { return x + 1; }
export const scale = (x: number) => x * 2;
function privateHelper() { return 0; }
export class Engine {
  run() { return 1; }
  private stop() { return 0; }
}
""",
        encoding="utf-8",
    )
    (repo / "barrel.ts").write_text(
        'export { build as make, scale } from "./kernel";\n',
        encoding="utf-8",
    )
    (repo / "star.ts").write_text(
        'export * from "./kernel";\n',
        encoding="utf-8",
    )
    (repo / "entry.ts").write_text(
        'export { make as create } from "./barrel";\n',
        encoding="utf-8",
    )

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "export surface fixture")

    reader = GitObjectReader(repo)
    project = analyze_typescript_project(
        reader,
        "HEAD",
        ["kernel.ts", "barrel.ts", "star.ts", "entry.ts"],
        str(COMPILER),
    )
    return build_semantic_graph(project)


def test_direct_exports_are_linked_to_original_declarations(export_graph):
    nodes = {node["id"]: node for node in export_graph["nodes"]}
    engine = next(
        node for node in export_graph["nodes"]
        if node["type"] == "DECLARATION"
        and node["name"] == "Engine"
    )
    edges = [
        edge for edge in export_graph["edges"]
        if edge["type"] == "EXPORTS"
        and edge["target"] == engine["id"]
        and nodes[edge["source"]]["path"] == "kernel.ts"
        and edge["evidence"]["export_kind"] == "DIRECT_EXPORT"
    ]
    assert len(edges) == 1
    assert edges[0]["evidence"]["exported_name"] == "Engine"


def test_reexport_alias_keeps_original_declaration_identity(export_graph):
    nodes = {node["id"]: node for node in export_graph["nodes"]}
    build = next(
        node for node in export_graph["nodes"]
        if node["type"] == "DECLARATION"
        and node["name"] == "build"
    )
    edges = [
        edge for edge in export_graph["edges"]
        if edge["type"] == "EXPORTS"
        and edge["target"] == build["id"]
        and edge["evidence"]["exported_name"] == "make"
    ]
    assert len(edges) == 1
    assert nodes[edges[0]["source"]]["path"] == "barrel.ts"


def test_star_reexport_is_recorded_without_new_declaration(export_graph):
    nodes = {node["id"]: node for node in export_graph["nodes"]}
    build = next(
        node for node in export_graph["nodes"]
        if node["type"] == "DECLARATION"
        and node["name"] == "build"
    )
    edges = [
        edge for edge in export_graph["edges"]
        if edge["type"] == "EXPORTS"
        and edge["target"] == build["id"]
        and nodes[edge["source"]]["path"] == "star.ts"
    ]
    assert len(edges) == 1
    assert edges[0]["evidence"]["export_kind"] == "STAR_RE_EXPORT"


def test_exported_class_does_not_export_private_member(export_graph):
    nodes = {node["id"]: node for node in export_graph["nodes"]}
    private_stop = next(
        node for node in export_graph["nodes"]
        if node["type"] == "DECLARATION"
        and node["name"] == "stop"
    )
    assert not any(
        edge["type"] == "EXPORTS" and edge["target"] == private_stop["id"]
        for edge in export_graph["edges"]
    )


@pytest.mark.parametrize(
    "entry_source, exported_name",
    [
        ('export * from "./external";', "build"),
        ('export { build as make } from "./external";', "make"),
    ],
)
def test_unresolved_external_export_is_not_reported_complete(
    tmp_path, entry_source, exported_name
):
    if not COMPILER.exists():
        pytest.skip("TypeScript compiler unavailable")

    repo = tmp_path / "unresolved-exports"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "are-test@example.invalid")
    _git(repo, "config", "user.name", "ARE Test")

    (repo / "external.ts").write_text(
        "export function build(x: number): number { return x + 1; }\n",
        encoding="utf-8",
    )
    (repo / "entry.ts").write_text(
        entry_source + "\n",
        encoding="utf-8",
    )

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "unresolved external export fixture")

    project = analyze_typescript_project(
        GitObjectReader(repo),
        "HEAD",
        ["entry.ts"],
        str(COMPILER),
    )

    entry = next(
        item for item in project["files"]
        if item["path"] == "entry.ts"
    )
    assert entry["export_resolution"] == "PARTIAL"

    semantic = build_semantic_graph(project)

    incomplete = [
        item for item in semantic["diagnostics"]
        if item.get("type") == "EXPORT_SURFACE_INCOMPLETE"
        and item.get("source_path") == "entry.ts"
    ]
    assert len(incomplete) == 1
    assert incomplete[0]["status"] == "PARTIAL"

    if entry_source.startswith("export *"):
        assert not any(
            item.get("exported_name") == exported_name
            for item in entry["exports"]
        )
    else:
        exported = [
            item for item in entry["exports"]
            if item.get("exported_name") == exported_name
        ]
        assert len(exported) == 1
        assert exported[0]["export_kind"] == "UNKNOWN"
        assert exported[0]["resolution"] == "UNKNOWN"
        assert exported[0]["target_declaration_id"] is None

        unknown = [
            item for item in semantic["diagnostics"]
            if item.get("type") == "EXPORT_TARGET_UNKNOWN"
            and item.get("source_path") == "entry.ts"
            and item.get("exported_name") == exported_name
        ]
        assert len(unknown) == 1
