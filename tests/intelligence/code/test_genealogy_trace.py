import pytest

from are.intelligence.code.genealogy import _trace_semantic_genealogy_unchecked as trace_semantic_genealogy


SCHEMA = "ARE_CODE_SEMANTIC_GRAPH_0.2"


def declaration(identity, name, path, fingerprint, shape=None, rename=None):
    return {
        "id": identity,
        "type": "DECLARATION",
        "declaration_id": identity,
        "name": name,
        "qualified_name": name,
        "kind": "function",
        "path": path,
        "declaration_fingerprint": fingerprint,
        "declaration_shape_fingerprint": shape or f"shape-{identity}",
        "declaration_rename_fingerprint": rename,
    }


def graph(commit, *declarations):
    return {
        "schema": SCHEMA,
        "commit": commit,
        "nodes": list(declarations),
        "edges": [],
    }


def test_tracks_modified_declaration_across_four_versions():
    result = trace_semantic_genealogy([
        graph("c1", declaration("d1", "build", "kernel.ts", "h1")),
        graph("c2", declaration("d2", "build", "kernel.ts", "h2")),
        graph("c3", declaration("d3", "build", "kernel.ts", "h3")),
        graph("c4", declaration("d4", "build", "kernel.ts", "h4")),
    ])

    assert len(result["trajectories"]) == 1
    trajectory = result["trajectories"][0]
    assert trajectory["status"] == "ACTIVE"
    assert [o["declaration_id"] for o in trajectory["observations"]] == [
        "d1", "d2", "d3", "d4"
    ]
    assert [t["classification"] for t in trajectory["transitions"]] == [
        "MODIFIED", "MODIFIED", "MODIFIED"
    ]


def test_tracks_move_then_rename_as_separate_transitions():
    result = trace_semantic_genealogy([
        graph("c1", declaration("d1", "build", "old.ts", "h1")),
        graph("c2", declaration(
            "d2", "build", "new.ts", "h1", rename="rename-proof"
        )),
        graph("c3", declaration(
            "d3", "construct", "new.ts", "h3", rename="rename-proof"
        )),
    ])

    trajectory = result["trajectories"][0]
    assert [
        transition["classification"]
        for transition in trajectory["transitions"]
    ] == ["MOVED", "RENAMED"]


def test_deleted_lineage_is_not_resurrected_by_identical_content():
    result = trace_semantic_genealogy([
        graph("c1", declaration("d1", "build", "kernel.ts", "same")),
        graph("c2"),
        graph("c3", declaration("d3", "build", "kernel.ts", "same")),
    ])

    assert len(result["trajectories"]) == 2
    old = next(t for t in result["trajectories"]
               if t["origin_declaration_id"] == "d1")
    new = next(t for t in result["trajectories"]
               if t["origin_declaration_id"] == "d3")
    assert old["status"] == "DELETED"
    assert new["status"] == "ACTIVE"
    assert old["lineage_id"] != new["lineage_id"]


def test_ambiguous_match_breaks_old_lineages():
    result = trace_semantic_genealogy([
        graph(
            "c1",
            declaration("a1", "first", "a.ts", "duplicate"),
            declaration("a2", "second", "b.ts", "duplicate"),
        ),
        graph("c2", declaration("b1", "third", "c.ts", "duplicate")),
    ])

    assert result["summary"]["ambiguous"] == 2
    assert len(result["trajectories"]) == 3
    assert sum(t["status"] == "AMBIGUOUS"
               for t in result["trajectories"]) == 2
    assert sum(t["origin_reason"] == "AMBIGUOUS_PREDECESSOR"
               for t in result["trajectories"]) == 1


def test_ambiguous_target_can_continue_only_from_its_new_lineage():
    result = trace_semantic_genealogy([
        graph(
            "c1",
            declaration("a1", "first", "a.ts", "duplicate"),
            declaration("a2", "second", "b.ts", "duplicate"),
        ),
        graph("c2", declaration("b1", "third", "c.ts", "duplicate")),
        graph("c3", declaration("c1", "third", "c.ts", "changed")),
    ])

    old = [
        t for t in result["trajectories"]
        if t["origin_declaration_id"] in {"a1", "a2"}
    ]
    restarted = next(
        t for t in result["trajectories"]
        if t["origin_declaration_id"] == "b1"
    )
    assert all(t["status"] == "AMBIGUOUS" for t in old)
    assert restarted["status"] == "ACTIVE"
    assert [o["declaration_id"] for o in restarted["observations"]] == [
        "b1", "c1"
    ]


def test_added_declaration_gets_new_lineage():
    result = trace_semantic_genealogy([
        graph("c1"),
        graph("c2", declaration("d2", "build", "kernel.ts", "h2")),
    ])

    assert len(result["trajectories"]) == 1
    assert result["trajectories"][0]["origin_reason"] == "NEW_DECLARATION"
    assert result["events"][0]["type"] == "ADDED"


def test_rejects_repeated_commits():
    with pytest.raises(ValueError, match="unique"):
        trace_semantic_genealogy([
            graph("same"),
            graph("same"),
        ])


def test_rejects_single_graph():
    with pytest.raises(ValueError, match="At least two"):
        trace_semantic_genealogy([graph("c1")])


def test_rejects_unsupported_schema():
    invalid = graph("c1")
    invalid["schema"] = "UNKNOWN"

    with pytest.raises(ValueError, match="schema"):
        trace_semantic_genealogy([invalid, graph("c2")])


def test_output_is_deterministic():
    inputs = [
        graph("c1", declaration("d1", "build", "kernel.ts", "h1")),
        graph("c2", declaration("d2", "build", "kernel.ts", "h2")),
    ]
    assert trace_semantic_genealogy(inputs) == trace_semantic_genealogy(inputs)


def test_production_readiness_remains_no_green():
    result = trace_semantic_genealogy([
        graph("c1"),
        graph("c2"),
    ])
    assert result["production_readiness"] == "NO_GREEN"

def test_lineage_index_contains_every_version_observation():
    result = trace_semantic_genealogy([
        graph("c1", declaration("d1", "build", "kernel.ts", "h1")),
        graph("c2", declaration("d2", "build", "kernel.ts", "h2")),
        graph("c3", declaration("d3", "build", "kernel.ts", "h3")),
    ])

    index = result["lineage_index"]
    assert [(item["commit"], item["declaration_id"]) for item in index] == [
        ("c1", "d1"),
        ("c2", "d2"),
        ("c3", "d3"),
    ]
    assert len({item["lineage_id"] for item in index}) == 1

def test_lineage_index_preserves_added_and_deleted_observations():
    result = trace_semantic_genealogy([
        graph("c1", declaration("d1", "old", "old.ts", "h1")),
        graph("c2", declaration("d2", "new", "new.ts", "h2")),
        graph("c3"),
    ])

    index = result["lineage_index"]
    assert [(item["commit"], item["declaration_id"]) for item in index] == [
        ("c1", "d1"),
        ("c2", "d2"),
    ]
    old = next(
        item for item in result["trajectories"]
        if item["origin_declaration_id"] == "d1"
    )
    new = next(
        item for item in result["trajectories"]
        if item["origin_declaration_id"] == "d2"
    )
    assert old["status"] == "DELETED"
    assert new["status"] == "DELETED"


def test_lineage_index_preserves_ambiguous_observations():
    result = trace_semantic_genealogy([
        graph(
            "c1",
            declaration("a1", "first", "a.ts", "duplicate"),
            declaration("a2", "second", "b.ts", "duplicate"),
        ),
        graph("c2", declaration("b1", "third", "c.ts", "duplicate")),
    ])

    index = result["lineage_index"]
    assert {(item["commit"], item["declaration_id"])
            for item in index} == {
        ("c1", "a1"),
        ("c1", "a2"),
        ("c2", "b1"),
    }

    assert result["summary"]["ambiguous"] == 2
    assert result["summary"]["ambiguous_groups"] == 1
    assert result["summary"]["ambiguous_targets"] == 1
    assert result["summary"]["ambiguous_origins"] == 1


def test_ambiguity_metrics_are_zero_without_ambiguous_matches():
    result = trace_semantic_genealogy([
        graph("c1", declaration("d1", "build", "kernel.ts", "h1")),
        graph("c2", declaration("d2", "build", "kernel.ts", "h2")),
    ])

    assert result["summary"]["ambiguous"] == 0
    assert result["summary"]["ambiguous_groups"] == 0
    assert result["summary"]["ambiguous_targets"] == 0
    assert result["summary"]["ambiguous_origins"] == 0

