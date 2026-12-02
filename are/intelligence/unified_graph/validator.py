from __future__ import annotations

from collections import Counter
from typing import Any

from .schema import EDGE_REQUIRED_KEYS, NODE_REQUIRED_KEYS, inspect_schema


def validate_graph(graph: dict[str, Any]) -> dict[str, Any]:
    errors = inspect_schema(graph)

    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])

    if not isinstance(nodes, list) or not isinstance(edges, list):
        return {
            "audit_status": "FAIL",
            "errors": errors,
            "warnings": [],
            "metrics": {},
            "production_readiness": "NO_GREEN",
        }

    node_ids = []
    edge_ids = []
    node_by_id = {}

    for index, node in enumerate(nodes):
        if not isinstance(node, dict):
            errors.append(f"node[{index}]_must_be_object")
            continue

        missing = NODE_REQUIRED_KEYS - node.keys()
        if missing:
            errors.append(f"node[{index}]_missing_keys:{sorted(missing)}")
            continue

        node_id = node["id"]
        if not isinstance(node_id, str) or not node_id:
            errors.append(f"node[{index}]_invalid_id")
            continue

        node_ids.append(node_id)
        node_by_id[node_id] = node

    for index, edge in enumerate(edges):
        if not isinstance(edge, dict):
            errors.append(f"edge[{index}]_must_be_object")
            continue

        missing = EDGE_REQUIRED_KEYS - edge.keys()
        if missing:
            errors.append(f"edge[{index}]_missing_keys:{sorted(missing)}")
            continue

        edge_id = edge["id"]
        if not isinstance(edge_id, str) or not edge_id:
            errors.append(f"edge[{index}]_invalid_id")
            continue

        edge_ids.append(edge_id)

        if edge["source"] not in node_by_id:
            errors.append(f"edge[{index}]_missing_source:{edge['source']}")

        if edge["target"] not in node_by_id:
            errors.append(f"edge[{index}]_missing_target:{edge['target']}")

        if not isinstance(edge["relation"], str) or not edge["relation"]:
            errors.append(f"edge[{index}]_invalid_relation")

        if not isinstance(edge["lineage_status"], str):
            errors.append(f"edge[{index}]_invalid_lineage_status")

    duplicate_nodes = [
        item for item, count in Counter(node_ids).items() if count > 1
    ]
    duplicate_edges = [
        item for item, count in Counter(edge_ids).items() if count > 1
    ]

    if duplicate_nodes:
        errors.append(f"duplicate_node_ids:{len(duplicate_nodes)}")

    if duplicate_edges:
        errors.append(f"duplicate_edge_ids:{len(duplicate_edges)}")

    node_types = Counter(
        n.get("node_type", "<missing>")
        for n in nodes if isinstance(n, dict)
    )
    relations = Counter(
        e.get("relation", "<missing>")
        for e in edges if isinstance(e, dict)
    )
    lineage = Counter(
        e.get("lineage_status", "<missing>")
        for e in edges if isinstance(e, dict)
    )

    declared_issues = graph.get("issues", [])
    declared_warnings = graph.get("warnings", [])
    limitations = graph.get("limitations", [])

    if errors:
        status = "FAIL"
    elif declared_issues:
        status = "PASS_WITH_LIMITATIONS"
    elif declared_warnings or limitations:
        status = "PASS_WITH_LIMITATIONS"
    else:
        status = "PASS"

    return {
        "audit_status": status,
        "production_readiness": "NO_GREEN",
        "errors": errors,
        "warnings": list(declared_warnings),
        "declared_issues": declared_issues,
        "limitations": limitations,
        "metrics": {
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "unique_node_ids": len(set(node_ids)),
            "unique_edge_ids": len(set(edge_ids)),
            "node_types": dict(sorted(node_types.items())),
            "relations": dict(sorted(relations.items())),
            "lineage_statuses": dict(sorted(lineage.items())),
        },
        "candidate_policy": {
            "automatic_promotion": False,
            "candidate_nodes": node_types.get("capability_candidate", 0),
            "candidate_only_preserved": True,
        },
    }
