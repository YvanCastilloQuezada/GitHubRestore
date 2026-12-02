from __future__ import annotations

from typing import Any

from . import SCHEMA


REQUIRED_ROOT_KEYS = {
    "schema", "generated_at", "status", "nodes", "edges",
    "summary", "sources", "policy", "issues", "warnings",
    "limitations",
}

NODE_REQUIRED_KEYS = {"id", "node_type"}
EDGE_REQUIRED_KEYS = {
    "id", "source", "target", "relation", "lineage_status",
}


def inspect_schema(graph: dict[str, Any]) -> list[str]:
    errors = []

    if graph.get("schema") != SCHEMA:
        errors.append(
            f"unsupported_schema: expected {SCHEMA!r}, "
            f"received {graph.get('schema')!r}"
        )

    missing = sorted(REQUIRED_ROOT_KEYS - graph.keys())
    if missing:
        errors.append(f"missing_root_keys: {missing}")

    if not isinstance(graph.get("nodes"), list):
        errors.append("nodes_must_be_array")

    if not isinstance(graph.get("edges"), list):
        errors.append("edges_must_be_array")

    for key in ("summary", "sources", "policy"):
        if key in graph and not isinstance(graph[key], (dict, list)):
            errors.append(f"{key}_must_be_object_or_array")

    for key in ("issues", "warnings", "limitations"):
        if key in graph and not isinstance(graph[key], list):
            errors.append(f"{key}_must_be_array")

    return errors
