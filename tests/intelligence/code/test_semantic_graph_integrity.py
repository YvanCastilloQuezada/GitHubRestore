import pytest

from are.intelligence.code.semantic_graph import validate_semantic_graph


def fixture_graph():
    declaration = {
        "id": "decl:target",
        "type": "DECLARATION",
        "declaration_id": "decl:target",
    }

    call = {
        "id": "call:source",
        "type": "CALL_SITE",
        "resolved_declaration_id": "decl:target",
        "resolution": "RESOLVED",
    }

    edge = {
        "id": "edge:call",
        "type": "CALLS",
        "source": "call:source",
        "target": "decl:target",
    }

    return [declaration, call], [edge]


def test_accepts_valid_call_edge():
    nodes, edges = fixture_graph()
    validate_semantic_graph(nodes, edges)


def test_rejects_call_to_missing_node():
    nodes, edges = fixture_graph()
    edges[0]["target"] = "decl:missing"

    with pytest.raises(ValueError, match="missing node"):
        validate_semantic_graph(nodes, edges)


def test_rejects_call_with_wrong_source_type():
    nodes, edges = fixture_graph()
    nodes[1]["type"] = "DECLARATION"

    with pytest.raises(ValueError, match="source must be a CALL_SITE"):
        validate_semantic_graph(nodes, edges)


def test_rejects_call_with_wrong_target_type():
    nodes, edges = fixture_graph()
    nodes[0]["type"] = "CALL_SITE"
    nodes[0]["id"] = "decl:target"
    nodes[0]["declaration_id"] = "decl:target"
    nodes[1]["id"] = "call:source"
    nodes[1]["resolved_declaration_id"] = "decl:target"
    nodes[0]["type"] = "CALL_SITE"

    with pytest.raises(ValueError, match="target must be a DECLARATION"):
        validate_semantic_graph(nodes, edges)


def test_rejects_declaration_identity_mismatch():
    nodes, edges = fixture_graph()
    nodes[0]["declaration_id"] = "decl:other"

    with pytest.raises(ValueError, match="does not match target"):
        validate_semantic_graph(nodes, edges)


def test_rejects_resolved_call_without_edge():
    nodes, _ = fixture_graph()

    with pytest.raises(ValueError, match="exactly one CALLS"):
        validate_semantic_graph(nodes, [])


def test_rejects_unresolved_call_with_edge():
    nodes, edges = fixture_graph()
    nodes[1]["resolution"] = "UNRESOLVED"

    with pytest.raises(ValueError, match="non-resolved call site"):
        validate_semantic_graph(nodes, edges)


def test_rejects_duplicate_node_identity():
    nodes, edges = fixture_graph()
    nodes.append(dict(nodes[0]))

    with pytest.raises(ValueError, match="duplicate node"):
        validate_semantic_graph(nodes, edges)

def test_rejects_unknown_call_resolution_state():
    nodes, _ = fixture_graph()
    nodes[1]["resolution"] = "OVERLOAD_SET"

    with pytest.raises(ValueError, match="unsupported resolution"):
        validate_semantic_graph(nodes, [])


def test_rejects_target_not_in_project_without_identity():
    nodes, _ = fixture_graph()
    nodes[1]["resolution"] = "TARGET_NOT_IN_PROJECT"
    nodes[1]["resolved_declaration_id"] = None

    with pytest.raises(ValueError, match="requires declaration identity"):
        validate_semantic_graph(nodes, [])


def test_rejects_unresolved_call_with_declaration_identity():
    nodes, _ = fixture_graph()
    nodes[1]["resolution"] = "UNRESOLVED"

    with pytest.raises(ValueError, match="cannot have declaration identity"):
        validate_semantic_graph(nodes, [])


def test_accepts_target_not_in_project_with_identity():
    nodes, _ = fixture_graph()
    nodes[1]["resolution"] = "TARGET_NOT_IN_PROJECT"

    validate_semantic_graph(nodes, [])


def test_accepts_unresolved_call_without_identity():
    nodes, _ = fixture_graph()
    nodes[1]["resolution"] = "UNRESOLVED"
    nodes[1]["resolved_declaration_id"] = None

    validate_semantic_graph(nodes, [])
