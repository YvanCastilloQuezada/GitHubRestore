import copy
import hashlib
import json

import pytest

from are.intelligence.code.capability_discovery import (
    _discover_capabilities_unchecked as discover_capabilities,
    validate_discovery_inputs,
)


def node(identity, node_type, **fields):
    return {"id": identity, "type": node_type, **fields}


def edge(identity, kind, source, target, status="RESOLVED", evidence=None):
    return {
        "id": identity, "type": kind, "source": source, "target": target,
        "status": status, "evidence": evidence or {},
    }


def export(name, source="f:api", target="d:api", edge_id="e:export"):
    return edge(edge_id, "EXPORTS", source, target, evidence={
        "exported_name": name, "export_kind": "DIRECT_EXPORT",
        "resolution": "RESOLVED",
    })


def graph(nodes, edges, diagnostics=None):
    return {
        "schema": "ARE_CODE_SEMANTIC_GRAPH_0.2",
        "repository": "repo-x",
        "commit": "commit-1",
        "nodes": nodes,
        "edges": edges,
        "diagnostics": diagnostics or [],
        "production_readiness": "NO_GREEN",
    }


def base_graph():
    nodes = [
        node("f:api", "FILE", path="api.ts", commit="commit-1"),
        node("f:core", "FILE", path="core.ts", commit="commit-1"),
        node("d:api", "DECLARATION", declaration_id="d:api", name="api",
             qualified_name="api", kind="function", path="api.ts", commit="commit-1"),
        node("d:core", "DECLARATION", declaration_id="d:core", name="core",
             qualified_name="core", kind="function", path="core.ts", commit="commit-1"),
        node("c:1", "CALL_SITE", callee="core", caller="api", path="api.ts",
             line=2, resolution="RESOLVED",
             resolved_declaration_id="d:core", commit="commit-1"),
    ]
    edges = [
        export("api"),
        edge("e:contains", "CONTAINS_CALL", "d:api", "c:1"),
        edge("e:calls", "CALLS", "c:1", "d:core"),
    ]
    return graph(nodes, edges)


def test_discovers_export_and_reachable_member():
    result = discover_capabilities(base_graph())
    candidate = result["candidates"][0]
    assert candidate["anchor"]["declaration_id"] == "d:api"
    assert {item["declaration_id"] for item in candidate["members"]} == {
        "d:api", "d:core"
    }
    assert result["production_readiness"] == "NO_GREEN"
    assert candidate["production_readiness"] == "NO_GREEN"


def test_cycles_terminate_and_do_not_duplicate_members():
    g = base_graph()
    g["nodes"].append(node(
        "c:2", "CALL_SITE", callee="api", caller="core", path="core.ts",
        line=3, resolution="RESOLVED", resolved_declaration_id="d:api",
        commit="commit-1",
    ))
    g["edges"].extend([
        edge("e:contains-2", "CONTAINS_CALL", "d:core", "c:2"),
        edge("e:calls-2", "CALLS", "c:2", "d:api"),
    ])
    candidate = discover_capabilities(g)["candidates"][0]
    assert len(candidate["members"]) == 2


def test_two_entrypoints_mark_shared_reachable_declaration():
    g = base_graph()
    g["nodes"].append(node(
        "d:other", "DECLARATION", declaration_id="d:other", name="other",
        qualified_name="other", kind="function", path="other.ts", commit="commit-1",
    ))
    g["nodes"].append(node("f:other", "FILE", path="other.ts", commit="commit-1"))
    g["edges"].extend([
        export("other", source="f:other", target="d:other", edge_id="e:export-other"),
        edge("e:contains-other", "CONTAINS_CALL", "d:other", "c:other"),
    ])
    g["nodes"].append(node(
        "c:other", "CALL_SITE", callee="core", caller="other", path="other.ts",
        line=5, resolution="RESOLVED", resolved_declaration_id="d:core",
        commit="commit-1",
    ))
    g["edges"].append(edge("e:calls-other", "CALLS", "c:other", "d:core"))
    result = discover_capabilities(g)
    assert len(result["candidates"]) == 2
    for candidate in result["candidates"]:
        assert any(item["declaration_id"] == "d:core"
                   for item in candidate["shared_dependencies"])
        member = next(item for item in candidate["members"]
                      if item["declaration_id"] == "d:core")
        assert member["role"] == "SHARED_DEPENDENCY"


@pytest.mark.parametrize("resolution, expected", [
    ("TARGET_NOT_IN_PROJECT", "TARGET_NOT_IN_PROJECT"),
    ("UNRESOLVED", "UNRESOLVED_TARGET"),
])
def test_non_resolved_calls_are_dependencies_not_members(resolution, expected):
    g = base_graph()
    call = next(n for n in g["nodes"] if n["id"] == "c:1")
    call["resolution"] = resolution
    if resolution == "UNRESOLVED":
        call["resolved_declaration_id"] = None
    g["edges"] = [e for e in g["edges"] if e["type"] != "CALLS"]
    result = discover_capabilities(g)
    candidate = result["candidates"][0]
    assert {m["declaration_id"] for m in candidate["members"]} == {"d:api"}
    assert expected in {u["type"] for u in candidate["uncertainties"]}


def test_partial_caller_is_not_attributed():
    g = base_graph()
    g["edges"] = [e for e in g["edges"] if e["type"] != "CONTAINS_CALL"]
    g["edges"].append(edge(
        "e:partial", "CONTAINS_CALL", "f:api", "c:1", status="PARTIAL",
        evidence={"caller_resolution": "AMBIGUOUS"},
    ))
    result = discover_capabilities(g)
    candidate = result["candidates"][0]
    assert {m["declaration_id"] for m in candidate["members"]} == {"d:api"}
    assert result["unattributed_calls"][0]["classification"] == "CALLER_AMBIGUOUS"
    assert result["unattributed_calls"][0]["attribution"] == "NOT_ASSIGNED_TO_CANDIDATE"


def test_genealogy_is_attached_only_for_matching_commit():
    g = base_graph()
    genealogy = {
        "schema": "ARE_CODE_GENEALOGY_TRACE_0.1",
        "lineage_index": [
            {"commit": "commit-1", "declaration_id": "d:api", "lineage_id": "L1"},
            {"commit": "old", "declaration_id": "d:core", "lineage_id": "L0"},
        ],
        "trajectories": [{"lineage_id": "L1", "status": "ACTIVE"}],
    }
    candidate = discover_capabilities(g, genealogy)["candidates"][0]
    by_id = {m["declaration_id"]: m for m in candidate["members"]}
    assert by_id["d:api"]["lineage_id"] == "L1"
    assert by_id["d:core"]["lineage_id"] is None
    assert "DECLARATION_NOT_IN_GENEALOGY" in {
        u["type"] for u in candidate["uncertainties"]
    }


def test_rejects_duplicate_node_ids_and_orphan_edges():
    g = base_graph()
    g["nodes"].append(copy.deepcopy(g["nodes"][0]))
    with pytest.raises(ValueError, match="Duplicate semantic node"):
        discover_capabilities(g)

    g = base_graph()
    g["edges"].append(edge("orphan", "CALLS", "missing", "d:core"))
    with pytest.raises(ValueError, match="missing node"):
        discover_capabilities(g)


def test_rejects_caller_relation_with_invalid_source_or_status():
    g = base_graph()
    g["edges"][1]["source"] = "f:api"
    with pytest.raises(ValueError, match="File caller relation must be PARTIAL"):
        discover_capabilities(g)


def test_rejects_genealogy_schema_and_duplicate_index_rows():
    g = base_graph()
    bad = {"schema": "wrong", "lineage_index": [], "trajectories": []}
    with pytest.raises(ValueError, match="genealogy trace schema"):
        discover_capabilities(g, bad)

    row = {"commit": "commit-1", "declaration_id": "d:api", "lineage_id": "L"}
    bad = {"schema": "ARE_CODE_GENEALOGY_TRACE_0.1",
           "lineage_index": [row, row],
           "trajectories": [{"lineage_id": "L"}]}
    with pytest.raises(ValueError, match="Duplicate genealogy"):
        discover_capabilities(g, bad)


def test_deterministic_and_input_is_not_mutated():
    g = base_graph()
    original = copy.deepcopy(g)
    first = discover_capabilities(g)
    second = discover_capabilities(g)
    assert first == second
    assert g == original


def test_export_surface_incomplete_is_recorded_for_entrypoint_file():
    g = base_graph()
    g["diagnostics"] = [{
        "type": "EXPORT_SURFACE_INCOMPLETE",
        "source_path": "api.ts",
        "status": "PARTIAL",
    }]
    candidate = discover_capabilities(g)["candidates"][0]
    assert "EXPORT_SURFACE_INCOMPLETE" in {
        u["type"] for u in candidate["uncertainties"]
    }


def test_resolved_support_import_is_preserved_as_candidate_boundary():
    g = base_graph()
    g["diagnostics"] = [{
        "type": "IMPORT_RESOLVED_IN_SUPPORT",
        "source_path": "api.ts",
        "support_path": "support.ts",
        "module": "./support",
        "line": 1,
        "status": "RESOLVED_OUTSIDE_SELECTED_SET",
    }]

    result = discover_capabilities(g)
    candidate = result["candidates"][0]

    boundary = [
        item for item in candidate["uncertainties"]
        if item["type"] == "IMPORT_RESOLVED_IN_SUPPORT"
    ]

    assert boundary == [{
        "type": "IMPORT_RESOLVED_IN_SUPPORT",
        "source_path": "api.ts",
        "support_path": "support.ts",
        "module": "./support",
        "line": 1,
        "status": "RESOLVED_OUTSIDE_SELECTED_SET",
    }]
    assert candidate["production_readiness"] == "NO_GREEN"
    assert result["production_readiness"] == "NO_GREEN"


def test_no_exports_returns_empty_no_green_result():
    g = base_graph()
    g["edges"] = [e for e in g["edges"] if e["type"] != "EXPORTS"]
    result = discover_capabilities(g)
    assert result["candidates"] == []
    assert result["production_readiness"] == "NO_GREEN"


def test_rejects_multiple_caller_attributions_for_one_call():
    g = base_graph()
    g["edges"].append(edge(
        "e:contains-duplicate", "CONTAINS_CALL", "d:api", "c:1"
    ))
    with pytest.raises(ValueError, match="exactly one CONTAINS_CALL"):
        discover_capabilities(g)


def test_ambiguous_genealogy_is_not_presented_as_confirmed_continuity():
    g = base_graph()
    genealogy = {
        "schema": "ARE_CODE_GENEALOGY_TRACE_0.1",
        "lineage_index": [
            {"commit": "commit-1", "declaration_id": "d:api", "lineage_id": "L1"},
            {"commit": "commit-1", "declaration_id": "d:core", "lineage_id": "L2"},
        ],
        "trajectories": [
            {"lineage_id": "L1", "status": "AMBIGUOUS"},
            {"lineage_id": "L2", "status": "ACTIVE"},
        ],
    }
    candidate = discover_capabilities(g, genealogy)["candidates"][0]
    api_member = next(m for m in candidate["members"]
                      if m["declaration_id"] == "d:api")
    assert api_member["lineage_status"] == "AMBIGUOUS"
    assert "GENEALOGY_AMBIGUOUS" in {
        item["type"] for item in candidate["uncertainties"]
    }


def test_candidate_identity_changes_across_commits():
    g1 = base_graph()
    g2 = copy.deepcopy(g1)
    g2["commit"] = "commit-2"
    for item in g2["nodes"]:
        item["commit"] = "commit-2"
    first = discover_capabilities(g1)["candidates"][0]["capability_id"]
    second = discover_capabilities(g2)["candidates"][0]["capability_id"]
    assert first != second


def test_empty_graph_is_valid_and_deterministic():
    g = graph([], [])
    first = discover_capabilities(g)
    assert first == discover_capabilities(g)
    assert first["candidates"] == []


def test_unattributed_call_does_not_contaminate_candidate_uncertainties():
    g = base_graph()

    g["nodes"].append(node(
        "c:unattributed", "CALL_SITE",
        callee="unknown", caller=None, path="core.ts",
        line=20, resolution="UNRESOLVED",
        resolved_declaration_id=None, commit="commit-1",
    ))

    g["edges"].append(edge(
        "e:unattributed",
        "CONTAINS_CALL",
        "f:core",
        "c:unattributed",
        status="PARTIAL",
        evidence={"caller_resolution": "NOT_IDENTIFIED"},
    ))

    result = discover_capabilities(g)

    candidate = result["candidates"][0]

    assert "CALLER_NOT_IDENTIFIED" not in {
        item["type"] for item in candidate["uncertainties"]
    }

    assert any(
        item["call_site_id"] == "c:unattributed"
        and item["classification"] == "CALLER_NOT_IDENTIFIED"
        for item in result["unattributed_calls"]
    )


def test_export_target_diagnostic_is_scoped_to_exported_name():
    g = base_graph()

    g["nodes"].append(node(
        "f:other", "FILE", path="other.ts", commit="commit-1"
    ))
    g["nodes"].append(node(
        "d:other", "DECLARATION",
        declaration_id="d:other",
        name="other",
        qualified_name="other",
        kind="function",
        path="other.ts",
        commit="commit-1",
    ))

    g["edges"].append(export(
        "other",
        source="f:other",
        target="d:other",
        edge_id="e:export-other",
    ))

    g["diagnostics"] = [{
        "type": "EXPORT_TARGET_NOT_IN_PROJECT",
        "source_path": "api.ts",
        "exported_name": "missingApi",
        "target_declaration_id": None,
        "target_symbol_id": "symbol-missing",
        "resolution": "TARGET_NOT_IN_PROJECT",
        "export_kind": "RE_EXPORT",
    }]

    result = discover_capabilities(g)

    by_name = {
        candidate["anchor"]["exported_name"]: candidate
        for candidate in result["candidates"]
    }

    assert "EXPORT_TARGET_NOT_IN_PROJECT" not in {
        item["type"] for item in by_name["api"]["uncertainties"]
    }
    assert "EXPORT_TARGET_NOT_IN_PROJECT" not in {
        item["type"] for item in by_name["other"]["uncertainties"]
    }



@pytest.mark.parametrize("diagnostic", [
    None,
    "not-an-object",
    {},
    {"type": "UNSUPPORTED_DIAGNOSTIC"},
    {
        "type": "EXPORT_TARGET_UNKNOWN",
        "source_path": "api.ts",
        "exported_name": "mystery",
        "target_declaration_id": None,
        "resolution": "TARGET_NOT_IN_PROJECT",
        "export_kind": "UNKNOWN",
    },
    {
        "type": "EXPORT_TARGET_NOT_IN_PROJECT",
        "source_path": "api.ts",
        "exported_name": "external",
        "target_declaration_id": "in-project-id",
        "resolution": "TARGET_NOT_IN_PROJECT",
        "export_kind": "RE_EXPORT",
    },
    {
        "type": "EXPORT_SURFACE_INCOMPLETE",
        "source_path": "api.ts",
        "status": "RESOLVED",
    },
    {
        "type": "IMPORT_NOT_IN_PROJECT",
        "source_path": "api.ts",
        "module": "./missing",
        "line": True,
        "status": "UNRESOLVED_OR_EXTERNAL",
    },
    {
        "type": "IMPORT_RESOLVED_IN_SUPPORT",
        "source_path": "api.ts",
        "support_path": "support.ts",
        "module": "./support",
        "line": True,
        "status": "RESOLVED_OUTSIDE_SELECTED_SET",
    },
    {
        "type": "IMPORT_RESOLVED_IN_SUPPORT",
        "source_path": "api.ts",
        "support_path": "support.ts",
        "module": "./support",
        "line": 1,
        "status": "UNRESOLVED_OR_EXTERNAL",
    },
    {
        "type": "IMPORT_RESOLVED_IN_SUPPORT",
        "source_path": "api.ts",
        "support_path": "",
        "module": "./support",
        "line": 1,
        "status": "RESOLVED_OUTSIDE_SELECTED_SET",
    },
])
def test_malformed_semantic_diagnostics_are_rejected(diagnostic):
    g = base_graph()
    g["diagnostics"] = [diagnostic]
    with pytest.raises(ValueError):
        discover_capabilities(g)


def test_unknown_export_is_preserved_without_external_classification():
    g = base_graph()
    g["diagnostics"] = [{
        "type": "EXPORT_TARGET_UNKNOWN",
        "source_path": "api.ts",
        "exported_name": "mystery",
        "target_declaration_id": None,
        "target_symbol_id": "symbol-mystery",
        "resolution": "UNKNOWN",
        "export_kind": "UNKNOWN",
    }]

    result = discover_capabilities(g)

    assert result["unattributed_exports"] == [{
        "source_path": "api.ts",
        "exported_name": "mystery",
        "target_declaration_id": None,
        "target_symbol_id": "symbol-mystery",
        "resolution": "UNKNOWN",
        "export_kind": "UNKNOWN",
        "classification": "EXPORT_TARGET_UNKNOWN",
        "attribution": "NOT_ASSIGNED_TO_CANDIDATE",
    }]


def test_missing_diagnostics_field_is_rejected():
    g = base_graph()
    del g["diagnostics"]
    with pytest.raises(ValueError, match="diagnostics must be a list"):
        discover_capabilities(g)


def test_resolved_export_with_unknown_provenance_keeps_no_green():
    g = base_graph()
    g["edges"][0]["evidence"]["export_kind"] = "UNKNOWN"

    result = discover_capabilities(g)
    candidate = result["candidates"][0]

    assert candidate["anchor"]["declaration_id"] == "d:api"
    assert "EXPORT_PROVENANCE_UNKNOWN" in {
        item["type"] for item in candidate["uncertainties"]
    }
    assert candidate["production_readiness"] == "NO_GREEN"
    assert result["production_readiness"] == "NO_GREEN"


def test_support_import_in_reached_member_file_is_preserved():
    g = base_graph()
    g["diagnostics"] = [{
        "type": "IMPORT_RESOLVED_IN_SUPPORT",
        "source_path": "core.ts",
        "support_path": "support/core-helper.ts",
        "module": "./support/core-helper",
        "line": 12,
        "status": "RESOLVED_OUTSIDE_SELECTED_SET",
    }]

    candidate = discover_capabilities(g)["candidates"][0]

    assert any(
        item["type"] == "SUPPORT_IMPORT"
        and item["source_path"] == "core.ts"
        and item["support_path"] == "support/core-helper.ts"
        for item in candidate["import_evidence"]
    )
    assert any(
        item["type"] == "IMPORT_RESOLVED_IN_SUPPORT"
        and item["source_path"] == "core.ts"
        for item in candidate["uncertainties"]
    )


def test_unresolved_import_in_reached_member_file_is_preserved():
    g = base_graph()
    g["diagnostics"] = [{
        "type": "IMPORT_NOT_IN_PROJECT",
        "source_path": "core.ts",
        "module": "./missing-runtime",
        "line": 19,
        "status": "UNRESOLVED_OR_EXTERNAL",
    }]

    candidate = discover_capabilities(g)["candidates"][0]

    assert any(
        item["type"] == "UNRESOLVED_OR_EXTERNAL"
        and item["source_path"] == "core.ts"
        and item["module"] == "./missing-runtime"
        for item in candidate["import_evidence"]
    )
    assert any(
        item["type"] == "IMPORT_NOT_IN_PROJECT"
        and item["source_path"] == "core.ts"
        for item in candidate["uncertainties"]
    )


def test_import_diagnostic_from_unreached_file_does_not_contaminate_candidate():
    g = base_graph()
    g["nodes"].append(node(
        "f:outsider", "FILE", path="outsider.ts", commit="commit-1"
    ))
    g["diagnostics"] = [{
        "type": "IMPORT_NOT_IN_PROJECT",
        "source_path": "outsider.ts",
        "module": "./unrelated",
        "line": 7,
        "status": "UNRESOLVED_OR_EXTERNAL",
    }]

    candidate = discover_capabilities(g)["candidates"][0]

    assert all(
        item["source_path"] != "outsider.ts"
        for item in candidate["import_evidence"]
    )
    assert all(
        item.get("source_path") != "outsider.ts"
        for item in candidate["uncertainties"]
    )


def test_internal_import_is_evidence_not_member_or_call():
    g = base_graph()
    g["edges"].append(edge(
        "e:import-api-core",
        "IMPORTS",
        "f:api",
        "f:core",
        evidence={"module": "./core", "line": 4},
    ))

    candidate = discover_capabilities(g)["candidates"][0]

    assert any(
        item["type"] == "INTERNAL_IMPORT"
        and item["source_path"] == "api.ts"
        and item["target_path"] == "core.ts"
        for item in candidate["import_evidence"]
    )
    assert {
        item["declaration_id"] for item in candidate["members"]
    } == {"d:api", "d:core"}
    assert not any(
        item["type"] == "IMPORTS" for item in candidate["evidence"]
    )


def test_shared_member_import_evidence_is_scoped_per_candidate():
    g = base_graph()
    g["nodes"].extend([
        node("f:other", "FILE", path="other.ts", commit="commit-1"),
        node(
            "d:other", "DECLARATION", declaration_id="d:other",
            name="other", qualified_name="other", kind="function",
            path="other.ts", commit="commit-1",
        ),
        node(
            "c:other", "CALL_SITE", callee="core", caller="other",
            path="other.ts", line=5, resolution="RESOLVED",
            resolved_declaration_id="d:core", commit="commit-1",
        ),
    ])
    g["edges"].extend([
        export("other", source="f:other", target="d:other",
               edge_id="e:export-other"),
        edge("e:contains-other", "CONTAINS_CALL", "d:other", "c:other"),
        edge("e:calls-other", "CALLS", "c:other", "d:core"),
    ])
    g["diagnostics"] = [
        {
            "type": "IMPORT_NOT_IN_PROJECT",
            "source_path": "api.ts",
            "module": "./api-only",
            "line": 2,
            "status": "UNRESOLVED_OR_EXTERNAL",
        },
        {
            "type": "IMPORT_NOT_IN_PROJECT",
            "source_path": "other.ts",
            "module": "./other-only",
            "line": 8,
            "status": "UNRESOLVED_OR_EXTERNAL",
        },
    ]

    result = discover_capabilities(g)
    candidates = {
        item["anchor"]["declaration_id"]: item
        for item in result["candidates"]
    }

    api_imports = {
        item["module"] for item in candidates["d:api"]["import_evidence"]
    }
    other_imports = {
        item["module"] for item in candidates["d:other"]["import_evidence"]
    }

    assert "./api-only" in api_imports
    assert "./other-only" not in api_imports
    assert "./other-only" in other_imports
    assert "./api-only" not in other_imports


def test_import_edge_validation_rejects_non_file_endpoints():
    g = base_graph()
    g["edges"].append(edge(
        "e:invalid-import",
        "IMPORTS",
        "d:api",
        "f:core",
        evidence={"module": "./core", "line": 1},
    ))

    with pytest.raises(ValueError, match="IMPORTS must connect FILE to FILE"):
        discover_capabilities(g)


def test_discovery_rejects_import_edge_with_non_resolved_status():
    g = base_graph()
    invalid = edge(
        "e:partial-import",
        "IMPORTS",
        "f:api",
        "f:core",
        status="PARTIAL",
        evidence={"module": "./core", "line": 4},
    )
    g["edges"].append(invalid)

    with pytest.raises(ValueError, match="IMPORTS must have RESOLVED status"):
        discover_capabilities(g)


def test_unresolved_import_uncertainty_preserves_legacy_contract():
    g = base_graph()
    g["diagnostics"] = [{
        "type": "IMPORT_NOT_IN_PROJECT",
        "source_path": "api.ts",
        "module": "./missing",
        "line": 9,
        "status": "UNRESOLVED_OR_EXTERNAL",
    }]

    candidate = discover_capabilities(g)["candidates"][0]
    uncertainty = next(
        item for item in candidate["uncertainties"]
        if item["type"] == "IMPORT_NOT_IN_PROJECT"
    )

    assert uncertainty == {
        "type": "IMPORT_NOT_IN_PROJECT",
        "source_path": "api.ts",
        "module": "./missing",
        "line": 9,
        "status": "UNRESOLVED_OR_EXTERNAL",
    }
    assert "source_file_id" not in uncertainty

    evidence = next(
        item for item in candidate["import_evidence"]
        if item["type"] == "UNRESOLVED_OR_EXTERNAL"
    )
    assert evidence["source_file_id"] == "f:api"


def test_discovery_rejects_import_edge_without_explicit_status():
    g = base_graph()
    invalid = {
        "id": "e:missing-status",
        "type": "IMPORTS",
        "source": "f:api",
        "target": "f:core",
        "evidence": {"module": "./core", "line": 4},
    }
    g["edges"].append(invalid)

    with pytest.raises(ValueError, match="IMPORTS must have RESOLVED status"):
        discover_capabilities(g)
