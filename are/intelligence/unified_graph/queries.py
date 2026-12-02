from __future__ import annotations

from typing import Any

from .provenance import describe_edge, describe_node


def query_graph(
    graph: dict[str, Any],
    *,
    node_type: str | None = None,
    relation: str | None = None,
    text: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    if limit < 1:
        raise ValueError("limit must be >= 1")

    needle = text.casefold() if text else None

    all_nodes = [
        n for n in graph.get("nodes", [])
        if isinstance(n, dict)
    ]
    all_edges = [
        e for e in graph.get("edges", [])
        if isinstance(e, dict)
    ]

    selected_nodes = [
        n for n in all_nodes
        if (not node_type or n.get("node_type") == node_type)
        and (not needle or needle in str(n).casefold())
    ]

    selected_edges = [
        e for e in all_edges
        if (not relation or e.get("relation") == relation)
        and (not needle or needle in str(e).casefold())
    ]

    # A node filter restricts edges to those incident to selected nodes.
    if node_type:
        selected_ids = {n.get("id") for n in selected_nodes}
        selected_edges = [
            e for e in selected_edges
            if e.get("source") in selected_ids
            or e.get("target") in selected_ids
        ]

    # A relation filter returns the endpoints of matching relationships.
    if relation:
        endpoint_ids = {
            endpoint
            for edge in selected_edges
            for endpoint in (edge.get("source"), edge.get("target"))
        }
        selected_nodes = [
            n for n in selected_nodes
            if n.get("id") in endpoint_ids
        ]

    return {
        "query": {
            "node_type": node_type,
            "relation": relation,
            "text": text,
            "limit": limit,
        },
        "candidate_policy": "CANDIDATES_NEVER_PROMOTED_AUTOMATICALLY",
        "nodes_total_matching": len(selected_nodes),
        "edges_total_matching": len(selected_edges),
        "nodes": [
            describe_node(n) for n in selected_nodes[:limit]
        ],
        "edges": [
            describe_edge(e) for e in selected_edges[:limit]
        ],
    }
