from __future__ import annotations

import copy
import hashlib

from collections import defaultdict
from typing import Any

from .git_provenance import GitProvenanceValidator, GitProvenanceError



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


def _compare_semantic_graphs_unchecked(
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
def _validate_graph_git_provenance(
    graph: dict[str, Any],
    provenance_validator: GitProvenanceValidator,
) -> dict[str, Any]:
    """Compare graph-carried evidence with the selected repository itself."""
    if not isinstance(graph, dict):
        raise ValueError("Semantic graph must be an object")
    if not isinstance(provenance_validator, GitProvenanceValidator):
        raise ValueError("A GitProvenanceValidator is required")

    provenance = graph.get("git_provenance")
    if not isinstance(provenance, dict):
        raise GitProvenanceError("Verified Git graph provenance is required")
    if provenance.get("schema") != "ARE_GIT_PROJECT_PROVENANCE_0.1":
        raise GitProvenanceError("Unsupported Git graph provenance schema")
    if provenance.get("status") != "VERIFIED":
        raise GitProvenanceError("Git graph provenance is not VERIFIED")
    if provenance.get("production_readiness") != "NO_GREEN":
        raise GitProvenanceError("Git provenance must remain NO_GREEN")

    identity = provenance_validator.identity.evidence()
    if provenance.get("repository_identity") != identity:
        raise GitProvenanceError("Graph repository identity does not match validator")

    commit = graph.get("commit")
    if not isinstance(commit, str) or not commit:
        raise GitProvenanceError("Semantic graph requires a commit")
    actual_commit = provenance_validator.inspect_commit(commit).evidence()
    if actual_commit["commit"] != commit:
        raise GitProvenanceError("Graph commit must use its canonical full object ID")
    if provenance.get("commit") != actual_commit:
        raise GitProvenanceError("Graph commit provenance does not match Git")
    if actual_commit["repository_identity"] != identity["identity_sha256"]:
        raise GitProvenanceError("Commit belongs to another repository identity")
    return provenance


def compare_semantic_graphs(
    base_graph: dict[str, Any],
    target_graph: dict[str, Any],
    *,
    provenance_validator: GitProvenanceValidator,
) -> dict[str, Any]:
    """Compare graphs only after validating their real Git provenance and ancestry."""
    _validate_graph_git_provenance(base_graph, provenance_validator)
    _validate_graph_git_provenance(target_graph, provenance_validator)
    sequence = provenance_validator.validate_sequence([
        base_graph.get("commit"), target_graph.get("commit")
    ])
    result = _compare_semantic_graphs_unchecked(base_graph, target_graph)
    result["repository_identity"] = provenance_validator.identity.identity_sha256
    result["git_sequence_provenance"] = sequence
    result["production_readiness"] = "NO_GREEN"
    return result






def _lineage_identity(origin_commit: str, declaration_id: str) -> str:
    """Return a deterministic ARE identity for a declaration lineage."""
    payload = f"{origin_commit}:{declaration_id}"
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"ARE-LINEAGE:{digest[:32]}"


def _trace_semantic_genealogy_unchecked(
    graphs: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Reconstruct declaration trajectories across an ordered graph sequence.

    Private algorithmic core. Git ancestry is verified by the public wrapper.

    A confirmed match carries its lineage forward. Added declarations and
    ambiguous targets start independent lineages. Deleted or ambiguous
    source lineages are closed and can never be silently resurrected.
    """
    if not isinstance(graphs, list) or len(graphs) < 2:
        raise ValueError("At least two ordered semantic graphs are required")

    commits = []
    declarations_by_commit = []

    for graph in graphs:
        if not isinstance(graph, dict):
            raise ValueError("Every semantic graph must be an object")

        commit = graph.get("commit")
        if not isinstance(commit, str) or not commit.strip():
            raise ValueError("Every graph requires a non-empty commit")

        commits.append(commit)
        declarations_by_commit.append(_declarations(graph))

    if len(commits) != len(set(commits)):
        raise ValueError("Semantic graph commits must be unique")

    trajectories: dict[str, dict[str, Any]] = {}
    events: list[dict[str, Any]] = []

    def start_lineage(
        commit: str,
        declaration: dict[str, Any],
        origin_reason: str,
    ) -> str:
        declaration_id = declaration["declaration_id"]
        lineage_id = _lineage_identity(commit, declaration_id)

        if lineage_id in trajectories:
            raise ValueError("Duplicate ARE lineage identity")

        trajectories[lineage_id] = {
            "lineage_id": lineage_id,
            "origin_commit": commit,
            "origin_declaration_id": declaration_id,
            "origin_reason": origin_reason,
            "status": "ACTIVE",
            "ended_at": None,
            "observations": [{
                "commit": commit,
                "declaration_id": declaration_id,
                "path": declaration.get("path"),
                "qualified_name": declaration.get("qualified_name"),
                "kind": declaration.get("kind"),
            }],
            "transitions": [],
        }
        return lineage_id

    first_commit = commits[0]
    current_lineages: dict[str, str] = {}
    lineage_index: list[dict[str, str]] = []

    for declaration in declarations_by_commit[0]:
        declaration_id = declaration["declaration_id"]
        lineage_id = start_lineage(
            first_commit, declaration, "INITIAL_OBSERVATION"
        )
        current_lineages[declaration_id] = lineage_id
        lineage_index.append({
            "commit": first_commit,
            "declaration_id": declaration_id,
            "lineage_id": lineage_id,
        })

    for index in range(1, len(graphs)):
        base_graph = graphs[index - 1]
        target_graph = graphs[index]
        base_commit = commits[index - 1]
        target_commit = commits[index]

        base_declarations = declarations_by_commit[index - 1]
        target_declarations = declarations_by_commit[index]

        base_ids = {
            item["declaration_id"] for item in base_declarations
        }
        target_by_id = {
            item["declaration_id"]: item for item in target_declarations
        }

        if set(current_lineages) != base_ids:
            raise ValueError(
                "Internal lineage coverage does not match base graph"
            )

        comparison = _compare_semantic_graphs_unchecked(base_graph, target_graph)

        matched_base = []
        matched_target = []
        deleted_ids = list(comparison["deleted_declarations"])
        added_ids = list(comparison["added_declarations"])
        ambiguous_base = []
        ambiguous_target = []

        next_lineages: dict[str, str] = {}

        for match in comparison["matches"]:
            base_id = match["base_declaration_id"]
            target_id = match["target_declaration_id"]

            if base_id not in current_lineages or target_id not in target_by_id:
                raise ValueError("Comparison references an unknown declaration")

            if base_id in matched_base or target_id in matched_target:
                raise ValueError("Comparison contains duplicate correspondence")

            lineage_id = current_lineages[base_id]
            target_declaration = target_by_id[target_id]
            trajectory = trajectories[lineage_id]

            trajectory["observations"].append({
                "commit": target_commit,
                "declaration_id": target_id,
                "path": target_declaration.get("path"),
                "qualified_name": target_declaration.get("qualified_name"),
                "kind": target_declaration.get("kind"),
            })

            transition = {
                "base_commit": base_commit,
                "target_commit": target_commit,
                "base_declaration_id": base_id,
                "target_declaration_id": target_id,
                "classification": match["classification"],
                "confidence": match.get("confidence"),
                "evidence": match.get("evidence", []),
            }
            trajectory["transitions"].append(transition)
            next_lineages[target_id] = lineage_id

            events.append({
                "type": match["classification"],
                "lineage_id": lineage_id,
                **transition,
            })
            matched_base.append(base_id)
            matched_target.append(target_id)

        for group in comparison["ambiguous_matches"]:
            ambiguous_base.extend(group.get("base", []))
            ambiguous_target.extend(group.get("target", []))

        # Every declaration must be accounted for exactly once.
        if (
            len(matched_base + deleted_ids + ambiguous_base) != len(base_ids)
            or set(matched_base + deleted_ids + ambiguous_base) != base_ids
        ):
            raise ValueError("Base declarations are not fully accounted for")

        if (
            len(matched_target + added_ids + ambiguous_target)
            != len(target_by_id)
            or set(matched_target + added_ids + ambiguous_target)
            != set(target_by_id)
        ):
            raise ValueError("Target declarations are not fully accounted for")

        for declaration_id in deleted_ids:
            lineage_id = current_lineages[declaration_id]
            trajectory = trajectories[lineage_id]
            trajectory["status"] = "DELETED"
            trajectory["ended_at"] = target_commit

            events.append({
                "type": "DELETED",
                "lineage_id": lineage_id,
                "base_commit": base_commit,
                "target_commit": target_commit,
                "base_declaration_id": declaration_id,
                "target_declaration_id": None,
                "evidence": ["NO_CONFIRMED_CORRESPONDENCE"],
            })

        for group in comparison["ambiguous_matches"]:
            base_group = group.get("base", [])
            target_group = group.get("target", [])

            base_lineages = []
            for declaration_id in base_group:
                lineage_id = current_lineages[declaration_id]
                base_lineages.append(lineage_id)
                trajectory = trajectories[lineage_id]
                trajectory["status"] = "AMBIGUOUS"
                trajectory["ended_at"] = target_commit

            target_lineages = []
            for declaration_id in target_group:
                lineage_id = start_lineage(
                    target_commit,
                    target_by_id[declaration_id],
                    "AMBIGUOUS_PREDECESSOR",
                )
                next_lineages[declaration_id] = lineage_id
                target_lineages.append(lineage_id)

            events.append({
                "type": "AMBIGUOUS",
                "base_commit": base_commit,
                "target_commit": target_commit,
                "base_declaration_ids": base_group,
                "target_declaration_ids": target_group,
                "base_lineage_ids": base_lineages,
                "target_lineage_ids": target_lineages,
                "reason": group.get("reason"),
                "evidence": ["IDENTITY_NOT_PROVEN"],
            })

        for declaration_id in added_ids:
            lineage_id = start_lineage(
                target_commit,
                target_by_id[declaration_id],
                "NEW_DECLARATION",
            )
            next_lineages[declaration_id] = lineage_id

            events.append({
                "type": "ADDED",
                "lineage_id": lineage_id,
                "base_commit": base_commit,
                "target_commit": target_commit,
                "base_declaration_id": None,
                "target_declaration_id": declaration_id,
                "evidence": ["NO_PREDECESSOR"],
            })

        if set(next_lineages) != set(target_by_id):
            raise ValueError("Target lineage coverage is incomplete")

        current_lineages = next_lineages

        for declaration_id, lineage_id in sorted(current_lineages.items()):
            lineage_index.append({
                "commit": target_commit,
                "declaration_id": declaration_id,
                "lineage_id": lineage_id,
            })

    active_count = sum(
        1 for item in trajectories.values()
        if item["status"] == "ACTIVE"
    )
    deleted_count = sum(
        1 for item in trajectories.values()
        if item["status"] == "DELETED"
    )
    ambiguous_count = sum(
        1 for item in trajectories.values()
        if item["status"] == "AMBIGUOUS"
    )
    ambiguous_groups = sum(
        1 for event in events if event["type"] == "AMBIGUOUS"
    )
    ambiguous_targets = sum(
        len(event["target_declaration_ids"])
        for event in events if event["type"] == "AMBIGUOUS"
    )
    ambiguous_origins = sum(
        1 for item in trajectories.values()
        if item["origin_reason"] == "AMBIGUOUS_PREDECESSOR"
    )

    return {
        "schema": "ARE_CODE_GENEALOGY_TRACE_0.1",
        "commits": commits,
        "trajectories": list(trajectories.values()),
        "events": events,
        "lineage_index": lineage_index,
        "summary": {
            "versions": len(graphs),
            "transitions": len(graphs) - 1,
            "trajectories": len(trajectories),
            "active": active_count,
            "deleted": deleted_count,
            "ambiguous": ambiguous_count,
            "ambiguous_groups": ambiguous_groups,
            "ambiguous_targets": ambiguous_targets,
            "ambiguous_origins": ambiguous_origins,
            "events": len(events),
        },
        "production_readiness": "NO_GREEN",
    }


def trace_semantic_genealogy(
    graphs: list[dict[str, Any]],
    *,
    provenance_validator: GitProvenanceValidator,
) -> dict[str, Any]:
    """Trace genealogy after validating every graph and the complete Git sequence."""
    if not isinstance(graphs, list) or len(graphs) < 2:
        raise ValueError("At least two ordered semantic graphs are required")
    for graph in graphs:
        _validate_graph_git_provenance(graph, provenance_validator)
    commits = [graph.get("commit") for graph in graphs]
    sequence = provenance_validator.validate_sequence(commits)
    result = _trace_semantic_genealogy_unchecked(graphs)
    result["repository_identity"] = provenance_validator.identity.identity_sha256
    # Keep each evidence channel independently mutable.
    result["git_sequence_provenance"] = copy.deepcopy(sequence)
    result["git_commit_provenance"] = copy.deepcopy(sequence["commits"])
    result["production_readiness"] = "NO_GREEN"
    return result
