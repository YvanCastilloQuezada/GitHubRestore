from __future__ import annotations

from collections import defaultdict
from typing import Any


SCHEMA = "ARE_CODE_GENEALOGY_0.3"


def _declarations(graph: dict[str, Any]) -> list[dict]:
    if graph.get("schema") != "ARE_CODE_SEMANTIC_GRAPH_0.2":
        raise ValueError("Unsupported semantic graph schema")

    result = [
        node for node in graph.get("nodes", [])
        if node.get("type") == "DECLARATION"
    ]

    seen = set()
    for node in result:
        identity = node.get("declaration_id")
        if not identity or identity in seen:
            raise ValueError("Missing or duplicate declaration identity")
        seen.add(identity)

    return result


def _group(items: list[dict], field: str) -> dict[str, list[dict]]:
    result = defaultdict(list)
    for item in items:
        value = item.get(field)
        if value:
            result[value].append(item)
    return result


def _location(item: dict) -> tuple:
    return (
        item.get("path"),
        item.get("qualified_name"),
        item.get("kind"),
    )


def _classify_exact(base: dict, target: dict) -> str:
    same_path = base.get("path") == target.get("path")
    same_name = (
        base.get("qualified_name") == target.get("qualified_name")
        and base.get("name") == target.get("name")
    )

    if same_path and same_name:
        return "UNCHANGED"
    if not same_path and same_name:
        return "MOVED"
    if same_path and not same_name:
        return "RENAMED"
    return "MOVED_AND_RENAMED"


def compare_semantic_graphs(
    base_graph: dict[str, Any],
    target_graph: dict[str, Any],
) -> dict[str, Any]:
    base_commit = base_graph.get("commit")
    target_commit = target_graph.get("commit")

    if not base_commit or not target_commit:
        raise ValueError("Both graph commits are required")

    if base_commit == target_commit:
        raise ValueError("Cannot compare a commit with itself")

    base = _declarations(base_graph)
    target = _declarations(target_graph)

    base_by_fingerprint = _group(base, "declaration_fingerprint")
    target_by_fingerprint = _group(target, "declaration_fingerprint")

    matches = []
    ambiguous = []
    matched_base = set()
    matched_target = set()
    blocked_base = set()
    blocked_target = set()

    # Stage 1: unique exact-content correspondence.
    for fingerprint, base_items in base_by_fingerprint.items():
        target_items = target_by_fingerprint.get(fingerprint, [])

        if not target_items:
            continue

        if len(base_items) == 1 and len(target_items) == 1:
            left = base_items[0]
            right = target_items[0]

            if left.get("kind") != right.get("kind"):
                ambiguous.append({
                    "base": [left["declaration_id"]],
                    "target": [right["declaration_id"]],
                    "reason": "EXACT_CONTENT_KIND_MISMATCH",
                    "fingerprint": fingerprint,
                })
                blocked_base.add(left["declaration_id"])
                blocked_target.add(right["declaration_id"])
                continue

            matches.append({
                "base_declaration_id": left["declaration_id"],
                "target_declaration_id": right["declaration_id"],
                "classification": _classify_exact(left, right),
                "confidence": "HIGH",
                "evidence": [
                    "EXACT_CONTENT_FINGERPRINT",
                    "DECLARATION_KIND_MATCH",
                ],
            })
            matched_base.add(left["declaration_id"])
            matched_target.add(right["declaration_id"])
        else:
            ambiguous.append({
                "base": [item["declaration_id"] for item in base_items],
                "target": [item["declaration_id"] for item in target_items],
                "reason": "NON_UNIQUE_EXACT_CONTENT",
                "fingerprint": fingerprint,
            })
            blocked_base.update(item["declaration_id"] for item in base_items)
            blocked_target.update(item["declaration_id"] for item in target_items)

    # Stage 2: unique declaration-rename correspondence.
    # This fingerprint is candidate evidence, not declaration identity.
    base_rename = _group(
        [
            item for item in base
            if (
                item["declaration_id"] not in matched_base
                and item["declaration_id"] not in blocked_base
            )
        ],
        "declaration_rename_fingerprint",
    )
    target_rename = _group(
        [
            item for item in target
            if (
                item["declaration_id"] not in matched_target
                and item["declaration_id"] not in blocked_target
            )
        ],
        "declaration_rename_fingerprint",
    )

    for fingerprint, left_items in base_rename.items():
        right_items = target_rename.get(fingerprint, [])
        if not right_items:
            continue

        if len(left_items) != 1 or len(right_items) != 1:
            ambiguous.append({
                "base": [item["declaration_id"] for item in left_items],
                "target": [item["declaration_id"] for item in right_items],
                "reason": "NON_UNIQUE_RENAME_FINGERPRINT",
                "rename_fingerprint": fingerprint,
            })
            blocked_base.update(
                item["declaration_id"] for item in left_items
            )
            blocked_target.update(
                item["declaration_id"] for item in right_items
            )
            continue

        left = left_items[0]
        right = right_items[0]

        if left.get("kind") != right.get("kind"):
            ambiguous.append({
                "base": [left["declaration_id"]],
                "target": [right["declaration_id"]],
                "reason": "RENAME_FINGERPRINT_KIND_MISMATCH",
                "rename_fingerprint": fingerprint,
            })
            blocked_base.add(left["declaration_id"])
            blocked_target.add(right["declaration_id"])
            continue

        classification = (
            "RENAMED"
            if left.get("path") == right.get("path")
            else "MOVED_AND_RENAMED"
        )

        matches.append({
            "base_declaration_id": left["declaration_id"],
            "target_declaration_id": right["declaration_id"],
            "classification": classification,
            "confidence": "HIGH",
            "evidence": [
                "EXACT_RENAME_FINGERPRINT",
                "DECLARATION_KIND_MATCH",
                "UNIQUE_RENAME_CORRESPONDENCE",
                "CONTENT_FINGERPRINT_CHANGED",
            ],
            "base_fingerprint": left.get("declaration_fingerprint"),
            "target_fingerprint": right.get("declaration_fingerprint"),
            "rename_fingerprint": fingerprint,
            "base_location": {
                "path": left.get("path"),
                "qualified_name": left.get("qualified_name"),
            },
            "target_location": {
                "path": right.get("path"),
                "qualified_name": right.get("qualified_name"),
            },
        })

        matched_base.add(left["declaration_id"])
        matched_target.add(right["declaration_id"])

    # Stage 3: same path, qualified name and kind.
    # This supports a modified declaration without claiming identity
    # based only on a matching name.
    target_by_location = defaultdict(list)
    for item in target:
        if (
            item["declaration_id"] not in matched_target
            and item["declaration_id"] not in blocked_target
        ):
            target_by_location[_location(item)].append(item)

    for left in base:
        left_id = left["declaration_id"]
        if left_id in matched_base or left_id in blocked_base:
            continue

        candidates = [
            item for item in target_by_location.get(_location(left), [])
            if (
                item["declaration_id"] not in matched_target
                and item["declaration_id"] not in blocked_target
            )
        ]

        if len(candidates) == 1:
            right = candidates[0]

            matches.append({
                "base_declaration_id": left_id,
                "target_declaration_id": right["declaration_id"],
                "classification": "MODIFIED",
                "confidence": "MEDIUM",
                "evidence": [
                    "SAME_REPOSITORY_PATH",
                    "SAME_QUALIFIED_NAME",
                    "SAME_DECLARATION_KIND",
                    "CONTENT_FINGERPRINT_CHANGED",
                ],
            })
            matched_base.add(left_id)
            matched_target.add(right["declaration_id"])

        elif len(candidates) > 1:
            ambiguous.append({
                "base": [left_id],
                "target": [
                    item["declaration_id"] for item in candidates
                ],
                "reason": "MULTIPLE_LOCATION_CANDIDATES",
            })
            blocked_base.add(left_id)
            blocked_target.update(item["declaration_id"] for item in candidates)

    # Stage 4: structural similarity is candidate evidence only.
    base_shapes = _group(
        [
            item for item in base
            if (
                item["declaration_id"] not in matched_base
                and item["declaration_id"] not in blocked_base
            )
        ],
        "declaration_shape_fingerprint",
    )
    target_shapes = _group(
        [
            item for item in target
            if (
                item["declaration_id"] not in matched_target
                and item["declaration_id"] not in blocked_target
            )
        ],
        "declaration_shape_fingerprint",
    )

    for fingerprint, left_items in base_shapes.items():
        right_items = target_shapes.get(fingerprint, [])
        if not right_items:
            continue

        ambiguous.append({
            "base": [item["declaration_id"] for item in left_items],
            "target": [item["declaration_id"] for item in right_items],
            "reason": "STRUCTURAL_SIMILARITY_REQUIRES_MORE_EVIDENCE",
            "shape_fingerprint": fingerprint,
        })
        blocked_base.update(item["declaration_id"] for item in left_items)
        blocked_target.update(item["declaration_id"] for item in right_items)

    added = [
        item["declaration_id"] for item in target
        if item["declaration_id"] not in matched_target
        and item["declaration_id"] not in blocked_target
    ]

    deleted = [
        item["declaration_id"] for item in base
        if item["declaration_id"] not in matched_base
        and item["declaration_id"] not in blocked_base
    ]

    return {
        "schema": SCHEMA,
        "base_commit": base_commit,
        "target_commit": target_commit,
        "matches": matches,
        "added_declarations": added,
        "deleted_declarations": deleted,
        "ambiguous_matches": ambiguous,
        "summary": {
            "base_declarations": len(base),
            "target_declarations": len(target),
            "confirmed_matches": len(matches),
            "added": len(added),
            "deleted": len(deleted),
            "ambiguous": len(ambiguous),
        },
        "production_readiness": "NO_GREEN",
    }
