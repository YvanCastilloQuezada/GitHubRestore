"""Read-only structural audit for ARE evidence/capability graphs."""

import json
from pathlib import Path


def _field(item, name, default=None):
    """Resolve a field from the node or its known attribute containers."""
    if not isinstance(item, dict):
        return default

    if name in item:
        return item[name]

    attributes = item.get("attributes")
    if not isinstance(attributes, dict):
        return default

    if name in attributes:
        return attributes[name]

    capability_attributes = attributes.get("capability_attributes")
    if isinstance(capability_attributes, dict) and name in capability_attributes:
        return capability_attributes[name]

    return default


def _is_capnode(node):
    return (
        isinstance(node, dict)
        and str(node.get("id", "")).startswith("CAPNODE-")
    )


def _is_candidate(node):
    return (
        isinstance(node, dict)
        and node.get("node_type") == "capability_candidate"
    )


def _is_caplink(edge):
    if not isinstance(edge, dict):
        return False

    edge_id = str(edge.get("id", ""))
    if edge_id.startswith("CAPLINK-"):
        return True

    relation = (
        edge.get("relationship_type")
        or edge.get("relation_type")
        or edge.get("edge_type")
        or edge.get("label")
        or edge.get("relation")
    )
    return relation == "capability_candidate_of"


def audit_graph(graph):
    """Audit graph structure without changing the supplied graph."""
    if not isinstance(graph, dict):
        raise ValueError("Graph root must be a JSON object")

    nodes = graph.get("nodes")
    edges = graph.get("edges")

    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise ValueError("Graph must contain nodes[] and edges[] arrays")

    issues = []
    findings = []

    node_ids = [
        node.get("id")
        for node in nodes
        if isinstance(node, dict) and node.get("id") is not None
    ]
    edge_ids = [
        edge.get("id")
        for edge in edges
        if isinstance(edge, dict) and edge.get("id") is not None
    ]

    node_id_set = set(node_ids)
    duplicate_node_ids = sorted(
        value for value in set(node_ids) if node_ids.count(value) > 1
    )
    duplicate_edge_ids = sorted(
        value for value in set(edge_ids) if edge_ids.count(value) > 1
    )

    if duplicate_node_ids:
        issues.append({
            "code": "DUPLICATE_NODE_IDS",
            "count": len(duplicate_node_ids),
            "ids": duplicate_node_ids[:50],
        })

    if duplicate_edge_ids:
        issues.append({
            "code": "DUPLICATE_EDGE_IDS",
            "count": len(duplicate_edge_ids),
            "ids": duplicate_edge_ids[:50],
        })

    dangling_edges = []
    malformed_edges = []

    for edge in edges:
        if not isinstance(edge, dict):
            malformed_edges.append("non_object_edge")
            continue

        source = edge.get("source")
        target = edge.get("target")

        if not source or not target:
            malformed_edges.append(edge.get("id", "edge_without_id"))
            continue

        if source not in node_id_set or target not in node_id_set:
            dangling_edges.append({
                "id": edge.get("id"),
                "source": source,
                "target": target,
            })

    if malformed_edges:
        issues.append({
            "code": "MALFORMED_EDGES",
            "count": len(malformed_edges),
            "examples": malformed_edges[:50],
        })

    if dangling_edges:
        issues.append({
            "code": "DANGLING_EDGES",
            "count": len(dangling_edges),
            "examples": dangling_edges[:50],
        })

    candidate_entities = [
        node for node in nodes
        if _is_candidate(node) and not _is_capnode(node)
    ]
    projections = [node for node in nodes if _is_capnode(node)]
    candidate_links = [edge for edge in edges if _is_caplink(edge)]

    entity_by_id = {
        node.get("id"): node
        for node in candidate_entities
        if node.get("id") is not None
    }
    projection_by_id = {
        node.get("id"): node
        for node in projections
        if node.get("id") is not None
    }

    projection_sources = {}
    unresolved_projections = []

    for projection in projections:
        source_id = _field(projection, "source_entity_id")
        if not source_id or source_id not in entity_by_id:
            unresolved_projections.append({
                "projection_id": projection.get("id"),
                "source_entity_id": source_id,
            })
        else:
            projection_sources.setdefault(source_id, []).append(
                projection.get("id")
            )

    invalid_links = []
    linked_entities = {}
    linked_projections = {}

    for edge in candidate_links:
        source = edge.get("source")
        target = edge.get("target")

        projection = projection_by_id.get(source)
        entity = entity_by_id.get(target)

        if projection is None or entity is None:
            invalid_links.append({
                "edge_id": edge.get("id"),
                "source": source,
                "target": target,
                "reason": "CAPLINK must connect CAPNODE projection to original candidate entity",
            })
            continue

        projection_source = _field(projection, "source_entity_id")
        if projection_source != target:
            invalid_links.append({
                "edge_id": edge.get("id"),
                "source": source,
                "target": target,
                "projection_source_entity_id": projection_source,
                "reason": "CAPNODE source_entity_id does not match CAPLINK target",
            })
            continue

        linked_entities.setdefault(target, []).append(edge.get("id"))
        linked_projections.setdefault(source, []).append(edge.get("id"))

    duplicate_projection_sources = {
        source: ids
        for source, ids in projection_sources.items()
        if len(ids) != 1
    }

    entities_without_projection = sorted(
        entity_id for entity_id in entity_by_id
        if entity_id not in projection_sources
    )

    projections_without_link = sorted(
        projection_id for projection_id in projection_by_id
        if projection_id not in linked_projections
    )

    entities_without_link = sorted(
        entity_id for entity_id in entity_by_id
        if entity_id not in linked_entities
    )

    missing_entity_provenance = []
    for entity in candidate_entities:
        if not entity.get("source_report") or not entity.get("source_pointer"):
            missing_entity_provenance.append(entity.get("id"))

    missing_projection_provenance = []
    for projection in projections:
        report_path = _field(projection, "report_path")
        json_pointer = _field(projection, "json_pointer")
        if not report_path or not json_pointer:
            missing_projection_provenance.append(projection.get("id"))

    if unresolved_projections:
        issues.append({
            "code": "UNRESOLVED_PROJECTIONS",
            "count": len(unresolved_projections),
            "examples": unresolved_projections[:50],
        })

    if duplicate_projection_sources:
        issues.append({
            "code": "NON_UNIQUE_PROJECTION_SOURCE",
            "count": len(duplicate_projection_sources),
            "examples": list(duplicate_projection_sources.items())[:50],
        })

    if entities_without_projection:
        issues.append({
            "code": "CANDIDATES_WITHOUT_PROJECTION",
            "count": len(entities_without_projection),
            "ids": entities_without_projection[:50],
        })

    if invalid_links:
        issues.append({
            "code": "INVALID_CAPLINK",
            "count": len(invalid_links),
            "examples": invalid_links[:50],
        })

    if projections_without_link:
        findings.append({
            "code": "PROJECTIONS_WITHOUT_CAPLINK",
            "count": len(projections_without_link),
            "ids": projections_without_link[:50],
        })

    if entities_without_link:
        findings.append({
            "code": "ENTITIES_WITHOUT_CAPLINK",
            "count": len(entities_without_link),
            "ids": entities_without_link[:50],
        })

    if missing_entity_provenance:
        findings.append({
            "code": "ENTITY_PROVENANCE_INCOMPLETE",
            "count": len(missing_entity_provenance),
            "ids": missing_entity_provenance[:50],
        })

    if missing_projection_provenance:
        findings.append({
            "code": "PROJECTION_PROVENANCE_INCOMPLETE",
            "count": len(missing_projection_provenance),
            "ids": missing_projection_provenance[:50],
        })

    status = "FAIL" if issues else "PASS_WITH_LIMITATIONS"

    return {
        "schema": "are.evidence_graph_audit.v1",
        "audit_status": status,
        "production_readiness": "NO_GREEN",
        "read_only": True,
        "metrics": {
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "candidate_entity_nodes": len(candidate_entities),
            "projection_nodes": len(projections),
            "candidate_links": len(candidate_links),
            "resolved_projections": len(projections) - len(unresolved_projections),
            "unresolved_projections": len(unresolved_projections),
            "entities_without_projection": len(entities_without_projection),
            "invalid_candidate_links": len(invalid_links),
            "entities_linked": len(linked_entities),
            "projections_linked": len(linked_projections),
            "missing_entity_provenance": len(missing_entity_provenance),
            "missing_projection_provenance": len(missing_projection_provenance),
            "duplicate_node_ids": len(duplicate_node_ids),
            "duplicate_edge_ids": len(duplicate_edge_ids),
            "dangling_edges": len(dangling_edges),
        },
        "issues": issues,
        "findings": findings,
        "limitations": [
            "Structural consistency does not prove runtime functionality.",
            "Candidate entities and CAPNODE projections are separate representations, not separate functional capabilities.",
            "Evidence provenance is checked for presence, not independently authenticated.",
            "Production readiness remains NO_GREEN.",
        ],
    }


def audit_graph_file(path):
    """Load and audit a graph JSON file. The source file is never modified."""
    source = Path(path).expanduser().resolve()
    with source.open("r", encoding="utf-8") as handle:
        graph = json.load(handle)

    result = audit_graph(graph)
    result["source_file"] = str(source)
    return result
