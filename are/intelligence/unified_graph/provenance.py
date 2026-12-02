from __future__ import annotations

from typing import Any


def describe_node(node: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": node.get("id"),
        "node_type": node.get("node_type"),
        "label": node.get("label"),
        "candidate_only": node.get("candidate_only"),
        "source_report": node.get("source_report"),
        "source_pointer": node.get("source_pointer"),
        "provenance": node.get("provenance"),
    }


def describe_edge(edge: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": edge.get("id"),
        "source": edge.get("source"),
        "target": edge.get("target"),
        "relation": edge.get("relation"),
        "lineage_status": edge.get("lineage_status"),
        "candidate_only": edge.get("candidate_only"),
        "provenance": edge.get("provenance"),
    }
