from are.intelligence.unified_graph.validator import validate_graph
from are.intelligence.unified_graph.queries import query_graph


def sample_graph():
    return {
        "schema": "ARE_UNIFIED_EVIDENCE_CAPABILITY_GRAPH_0.1",
        "generated_at": "2026-11-30T00:00:00Z",
        "status": "PASS_WITH_LIMITATIONS",
        "nodes": [
            {
                "id": "A",
                "node_type": "capability_candidate",
                "candidate_only": True,
            },
            {
                "id": "B",
                "node_type": "repository",
            },
        ],
        "edges": [
            {
                "id": "E1",
                "source": "A",
                "target": "B",
                "relation": "capability_candidate_of",
                "lineage_status": "SOURCE_ID_MATCH",
                "candidate_only": True,
            }
        ],
        "summary": {},
        "sources": [],
        "policy": {
            "candidate_evidence_never_promoted_automatically": True
        },
        "issues": [],
        "warnings": [],
        "limitations": ["Test fixture"],
    }


def test_valid_graph_preserves_no_green():
    report = validate_graph(sample_graph())
    assert report["audit_status"] == "PASS_WITH_LIMITATIONS"
    assert report["production_readiness"] == "NO_GREEN"


def test_dangling_endpoint_fails():
    graph = sample_graph()
    graph["edges"][0]["target"] = "MISSING"
    report = validate_graph(graph)
    assert report["audit_status"] == "FAIL"
    assert any("missing_target" in error for error in report["errors"])


def test_duplicate_node_id_fails():
    graph = sample_graph()
    graph["nodes"].append(dict(graph["nodes"][0]))
    report = validate_graph(graph)
    assert report["audit_status"] == "FAIL"
    assert any("duplicate_node_ids" in error for error in report["errors"])


def test_candidate_is_not_promoted():
    result = query_graph(
        sample_graph(),
        node_type="capability_candidate",
    )
    assert result["nodes_total_matching"] == 1
    assert result["nodes"][0]["candidate_only"] is True
    assert result["candidate_policy"] == (
        "CANDIDATES_NEVER_PROMOTED_AUTOMATICALLY"
    )


def test_relation_query():
    result = query_graph(
        sample_graph(),
        relation="capability_candidate_of",
    )
    assert result["edges_total_matching"] == 1
    assert result["edges"][0]["lineage_status"] == "SOURCE_ID_MATCH"


def test_query_limit_must_be_positive():
    try:
        query_graph(sample_graph(), limit=0)
    except ValueError:
        return
    raise AssertionError("Expected ValueError")


def test_candidate_query_returns_only_incident_edges():
    result = query_graph(
        sample_graph(),
        node_type="capability_candidate",
    )
    assert result["nodes_total_matching"] == 1
    assert result["edges_total_matching"] == 1


def test_relation_query_returns_only_endpoint_nodes():
    result = query_graph(
        sample_graph(),
        relation="capability_candidate_of",
    )
    assert result["nodes_total_matching"] == 2
    assert result["edges_total_matching"] == 1


def test_combined_filters_are_intersected():
    result = query_graph(
        sample_graph(),
        node_type="repository",
        relation="capability_candidate_of",
    )
    assert result["nodes_total_matching"] == 1
    assert result["nodes"][0]["id"] == "B"
    assert result["edges_total_matching"] == 1
