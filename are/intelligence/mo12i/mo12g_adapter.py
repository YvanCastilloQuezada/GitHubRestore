from __future__ import annotations

from collections import Counter
from typing import Any
import hashlib
import json


SUPPORTED_SCHEMA = "ARE_CAPABILITY_EVIDENCE_GRAPH_0.1.1"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json_hash(value: Any) -> str:
    payload = json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return sha256_bytes(payload)


def normalize_graph(
    graph: dict,
    graph_sha256: str | None = None,
) -> dict:
    if not isinstance(graph, dict):
        raise ValueError("graph_not_object")

    if graph.get("schema") != SUPPORTED_SCHEMA:
        raise ValueError("unsupported_graph_schema")

    required = {
        "nodes", "edges", "reports", "summary",
        "issues", "limitations",
    }
    missing = sorted(required - set(graph.keys()))
    if missing:
        raise ValueError(f"missing_required_fields:{','.join(missing)}")

    if not isinstance(graph["nodes"], list):
        raise ValueError("nodes_not_list")
    if not isinstance(graph["edges"], list):
        raise ValueError("edges_not_list")
    if not isinstance(graph["reports"], list):
        raise ValueError("reports_not_list")

    nodes = graph["nodes"]
    edges = graph["edges"]
    reports = graph["reports"]

    node_ids = [n.get("id") for n in nodes if isinstance(n, dict)]
    edge_ids = [e.get("id") for e in edges if isinstance(e, dict)]
    node_id_set = set(node_ids)

    duplicate_node_ids = sorted(
        k for k, v in Counter(node_ids).items() if v > 1
    )
    duplicate_edge_ids = sorted(
        k for k, v in Counter(edge_ids).items() if v > 1
    )

    missing_node_ids = sum(
        1 for n in nodes
        if not isinstance(n, dict) or not n.get("id")
    )
    missing_edge_ids = sum(
        1 for e in edges
        if not isinstance(e, dict) or not e.get("id")
    )

    dangling_sources = [
        e.get("id") for e in edges
        if isinstance(e, dict) and e.get("source") not in node_id_set
    ]
    dangling_targets = [
        e.get("id") for e in edges
        if isinstance(e, dict) and e.get("target") not in node_id_set
    ]

    missing_relations = sum(
        1 for e in edges
        if not isinstance(e, dict) or not e.get("relation")
    )

    # Preserve original IDs and source attributes.
    normalized_nodes = []
    evidence_lineage = []

    for n in nodes:
        if not isinstance(n, dict):
            continue

        attrs = n.get("attributes", {})
        if not isinstance(attrs, dict):
            attrs = {}

        record = {
            "entity_id": n.get("id"),
            "entity_type": n.get("type"),
            "label": n.get("label"),
            "attributes": attrs,
            "source_report": attrs.get("report_path"),
            "source_pointer": attrs.get("json_pointer"),
            "candidate_only": bool(attrs.get("candidate_only", False)),
            "normalization": "loss_preserving_v0.1",
        }
        normalized_nodes.append(record)

        evidence_lineage.append({
            "record_kind": "node",
            "record_id": n.get("id"),
            "source_report": attrs.get("report_path"),
            "source_pointer": attrs.get("json_pointer"),
        })

    normalized_relationships = []
    for e in edges:
        if not isinstance(e, dict):
            continue

        attrs = e.get("attributes", {})
        if not isinstance(attrs, dict):
            attrs = {}

        normalized_relationships.append({
            "relationship_id": e.get("id"),
            "source_entity_id": e.get("source"),
            "target_entity_id": e.get("target"),
            "relationship_type": e.get("relation"),
            "attributes": attrs,
            "source_report": attrs.get("report_path"),
            "source_pointer": attrs.get("json_pointer"),
            "normalization": "loss_preserving_v0.1",
        })

        evidence_lineage.append({
            "record_kind": "edge",
            "record_id": e.get("id"),
            "source_report": attrs.get("report_path"),
            "source_pointer": attrs.get("json_pointer"),
        })

    normalized_nodes.sort(
        key=lambda x: (str(x.get("entity_type")), str(x.get("entity_id")))
    )
    normalized_relationships.sort(
        key=lambda x: str(x.get("relationship_id"))
    )
    evidence_lineage.sort(
        key=lambda x: (str(x.get("record_kind")), str(x.get("record_id")))
    )

    source_registry = []
    for r in reports:
        if not isinstance(r, dict):
            continue
        source_registry.append({
            "source_path": r.get("path"),
            "source_sha256": r.get("sha256"),
            "source_kind": "report",
            "registration_status": "DECLARED_IN_GRAPH",
        })
    source_registry.sort(key=lambda x: str(x.get("source_path")))

    capability_candidates = [
        n for n in normalized_nodes
        if n.get("entity_type") == "capability_candidate"
    ]

    node_type_counts = dict(sorted(Counter(
        str(n.get("entity_type")) for n in normalized_nodes
    ).items()))

    relationship_type_counts = dict(sorted(Counter(
        str(e.get("relationship_type")) for e in normalized_relationships
    ).items()))

    integrity = {
        "nodes_total": len(normalized_nodes),
        "relationships_total": len(normalized_relationships),
        "duplicate_node_ids": duplicate_node_ids,
        "duplicate_relationship_ids": duplicate_edge_ids,
        "missing_node_ids": missing_node_ids,
        "missing_relationship_ids": missing_edge_ids,
        "dangling_sources": dangling_sources,
        "dangling_targets": dangling_targets,
        "missing_relationship_types": missing_relations,
        "structural_integrity_pass": (
            not duplicate_node_ids
            and not duplicate_edge_ids
            and missing_node_ids == 0
            and missing_edge_ids == 0
            and not dangling_sources
            and not dangling_targets
            and missing_relations == 0
        ),
    }

    adapter_manifest = {
        "adapter": "MO12G_TO_MO12I",
        "version": "0.1.0",
        "source_schema": graph.get("schema"),
        "source_tool_version": graph.get("tool_version"),
        "source_generated_at": graph.get("generated_at"),
        "source_graph_sha256": graph_sha256,
        "normalized_content_sha256": canonical_json_hash({
            "nodes": normalized_nodes,
            "relationships": normalized_relationships,
            "sources": source_registry,
        }),
        "normalization_policy": "preserve_original_ids_attributes_and_lineage",
        "candidate_policy": "capability_candidates_remain_unverified",
        "execution_policy": "read_only_no_repository_mutations",
    }

    return {
        "schema": "ARE_MO12G_NORMALIZED_ADAPTER_0.1.0",
        "adapter_manifest": adapter_manifest,
        "summary": {
            "source_nodes": len(nodes),
            "normalized_nodes": len(normalized_nodes),
            "source_edges": len(edges),
            "normalized_relationships": len(normalized_relationships),
            "source_reports": len(reports),
            "capability_candidates": len(capability_candidates),
            "node_type_counts": node_type_counts,
            "relationship_type_counts": relationship_type_counts,
        },
        "source_registry": source_registry,
        "normalized_nodes": normalized_nodes,
        "normalized_relationships": normalized_relationships,
        "candidate_capability_registry": capability_candidates,
        "evidence_lineage": evidence_lineage,
        "integrity_report": integrity,
        "warnings": graph.get("limitations", []),
        "source_issues": graph.get("issues", []),
    }
