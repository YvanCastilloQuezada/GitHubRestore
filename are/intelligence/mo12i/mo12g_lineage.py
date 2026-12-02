from collections import Counter
from typing import Any


SCHEMA = "ARE_MO12G_LINEAGE_ENRICHMENT_0.1.1"


def _as_sources(value: Any) -> set[str]:
    if value is None:
        return set()
    if isinstance(value, str):
        return {value} if value.strip() else set()
    if isinstance(value, (list, tuple, set)):
        return {
            str(item).strip()
            for item in value
            if item is not None and str(item).strip()
        }
    return set()


def _node_sources(node: dict) -> set[str]:
    attrs = node.get("attributes") or {}
    sources = set()
    sources.update(_as_sources(node.get("source_report")))
    sources.update(_as_sources(attrs.get("report_path")))
    sources.update(_as_sources(attrs.get("source_report")))
    sources.update(_as_sources(attrs.get("sources")))
    return sources


def _relationship_direct_sources(rel: dict) -> set[str]:
    attrs = rel.get("attributes") or {}
    sources = set()
    sources.update(_as_sources(rel.get("source_report")))
    sources.update(_as_sources(attrs.get("report_path")))
    sources.update(_as_sources(attrs.get("source_report")))
    sources.update(_as_sources(attrs.get("sources")))
    return sources


def enrich_lineage(adapter: dict) -> dict:
    if adapter.get("schema") != "ARE_MO12G_NORMALIZED_ADAPTER_0.1.0":
        raise ValueError("Unsupported MO-12G adapter schema")

    nodes = adapter.get("normalized_nodes")
    relationships = adapter.get("normalized_relationships")

    if not isinstance(nodes, list) or not isinstance(relationships, list):
        raise ValueError("Adapter nodes/relationships must be lists")

    node_index = {}
    for node in nodes:
        if not isinstance(node, dict):
            raise ValueError("Invalid node record")
        node_id = node.get("entity_id")
        if not node_id:
            raise ValueError("Node missing entity_id")
        if node_id in node_index:
            raise ValueError(f"Duplicate entity_id: {node_id}")
        node_index[node_id] = node

    enriched = []
    status_counts = Counter()
    unresolved_count = 0
    missing_endpoint_count = 0
    endpoint_context_mismatch_count = 0

    for rel in relationships:
        if not isinstance(rel, dict):
            raise ValueError("Invalid relationship record")

        rid = rel.get("relationship_id")
        if not rid:
            raise ValueError("Relationship missing relationship_id")

        source_id = rel.get("source_entity_id")
        target_id = rel.get("target_entity_id")
        source_node = node_index.get(source_id)
        target_node = node_index.get(target_id)

        missing_endpoints = []
        if source_node is None:
            missing_endpoints.append("source")
        if target_node is None:
            missing_endpoints.append("target")

        endpoint_sources = set()
        if source_node is not None:
            endpoint_sources.update(_node_sources(source_node))
        if target_node is not None:
            endpoint_sources.update(_node_sources(target_node))

        direct_sources = _relationship_direct_sources(rel)

        if missing_endpoints:
            status = "MISSING_ENDPOINT"
            missing_endpoint_count += 1
        elif direct_sources:
            if endpoint_sources and not endpoint_sources.issubset(direct_sources):
                status = "DIRECT_WITH_ENDPOINT_CONTEXT"
                endpoint_context_mismatch_count += 1
            else:
                status = "DIRECT"
        elif len(endpoint_sources) > 1:
            status = "MULTI_SOURCE"
        elif len(endpoint_sources) == 1:
            status = "INFERRED_FROM_ENDPOINTS"
        else:
            status = "UNRESOLVED"
            unresolved_count += 1

        all_sources = sorted(direct_sources | endpoint_sources)
        status_counts[status] += 1

        enriched.append({
            "relationship_id": rid,
            "source_entity_id": source_id,
            "target_entity_id": target_id,
            "relationship_type": rel.get("relationship_type"),
            "lineage_status": status,
            "direct_sources": sorted(direct_sources),
            "endpoint_sources": sorted(endpoint_sources),
            "combined_sources": all_sources,
            "missing_endpoints": missing_endpoints,
            "source_pointer": rel.get("source_pointer"),
            "attributes": rel.get("attributes") or {},
        })

    enriched.sort(key=lambda item: str(item["relationship_id"]))

    summary = {
        "nodes_total": len(nodes),
        "relationships_total": len(relationships),
        "lineage_records": len(enriched),
        "status_counts": dict(sorted(status_counts.items())),
        "direct_records": status_counts.get("DIRECT", 0),
        "inferred_records": status_counts.get("INFERRED_FROM_ENDPOINTS", 0),
        "multi_source_records": status_counts.get("MULTI_SOURCE", 0),
        "direct_with_endpoint_context": status_counts.get(
            "DIRECT_WITH_ENDPOINT_CONTEXT", 0
        ),
        "unresolved_records": unresolved_count,
        "missing_endpoint_records": missing_endpoint_count,
        "endpoint_context_mismatch_records": endpoint_context_mismatch_count,
    }

    return {
        "schema": SCHEMA,
        "version": "0.1.1",
        "source_adapter_schema": adapter.get("schema"),
        "source_adapter_manifest": adapter.get("adapter_manifest", {}),
        "summary": summary,
        "relationships": enriched,
        "policies": {
            "direct_source_is_preserved": True,
            "endpoint_sources_are_context_not_automatic_conflict": True,
            "missing_endpoint_is_not_inferred_as_unresolved": True,
            "candidate_capabilities_are_not_promoted": True,
            "classification_is_provenance_not_runtime_verification": True,
        },
    }
