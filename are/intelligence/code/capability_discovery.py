"""Discover structural capability candidates from ARE semantic code graphs.

Discovery is evidence-preserving and deliberately never promotes candidates to
production readiness. It does not infer runtime behavior or Git ancestry.
"""
from __future__ import annotations

import hashlib
import copy
import json
from collections import defaultdict, deque
from typing import Any

from .git_provenance import GitProvenanceValidator, GitProvenanceError

SEMANTIC_GRAPH_SCHEMA = "ARE_CODE_SEMANTIC_GRAPH_0.2"
GENEALOGY_TRACE_SCHEMA = "ARE_CODE_GENEALOGY_TRACE_0.1"
SCHEMA = "ARE_CAPABILITY_CANDIDATE_0.1"

_EXPORT_KINDS = {"DIRECT_EXPORT", "RE_EXPORT", "STAR_RE_EXPORT", "UNKNOWN"}
_CALL_RESOLUTIONS = {"RESOLVED", "TARGET_NOT_IN_PROJECT", "UNRESOLVED"}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _stable_capability_id(repository: str | None, commit: str, declaration_id: str) -> str:
    payload = json.dumps(
        [repository, commit, declaration_id],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"ARE-CAPABILITY:{digest[:32]}"


def _validate_diagnostics(diagnostics: Any) -> list[dict]:
    """Validate diagnostics emitted by the semantic graph producer."""
    _require(isinstance(diagnostics, list),
             "Semantic graph diagnostics must be a list")

    allowed_types = {
        "EXPORT_TARGET_NOT_IN_PROJECT",
        "EXPORT_TARGET_UNKNOWN",
        "EXPORT_SURFACE_INCOMPLETE",
        "IMPORT_NOT_IN_PROJECT",
        "IMPORT_RESOLVED_IN_SUPPORT",
        "CALL_TARGET_NOT_RESOLVED",
    }

    export_kinds = {
        "DIRECT_EXPORT", "RE_EXPORT", "STAR_RE_EXPORT", "UNKNOWN"
    }

    for index, diagnostic in enumerate(diagnostics):
        _require(isinstance(diagnostic, dict),
                 f"Diagnostic at index {index} must be an object")

        typ = diagnostic.get("type")
        _require(typ in allowed_types,
                 f"Unsupported semantic diagnostic type at index {index}: {typ}")

        if typ in {
            "EXPORT_TARGET_NOT_IN_PROJECT",
            "EXPORT_TARGET_UNKNOWN",
        }:
            for field in ("source_path", "exported_name"):
                value = diagnostic.get(field)
                _require(isinstance(value, str) and bool(value.strip()),
                         f"{typ} requires a non-empty {field}")

            expected_resolution = (
                "TARGET_NOT_IN_PROJECT"
                if typ == "EXPORT_TARGET_NOT_IN_PROJECT"
                else "UNKNOWN"
            )
            _require(diagnostic.get("resolution") == expected_resolution,
                     f"{typ} has inconsistent resolution")

            _require(diagnostic.get("target_declaration_id") is None,
                     f"{typ} cannot claim an in-project declaration identity")

            symbol_id = diagnostic.get("target_symbol_id")
            _require(symbol_id is None or (
                isinstance(symbol_id, str) and bool(symbol_id)
            ), f"{typ} has invalid target_symbol_id")

            _require(diagnostic.get("export_kind") in export_kinds,
                     f"{typ} has invalid export_kind")

        elif typ == "EXPORT_SURFACE_INCOMPLETE":
            path = diagnostic.get("source_path")
            _require(isinstance(path, str) and bool(path.strip()),
                     "EXPORT_SURFACE_INCOMPLETE requires source_path")
            _require(diagnostic.get("status") in {"PARTIAL", "UNKNOWN"},
                     "EXPORT_SURFACE_INCOMPLETE has invalid status")

        elif typ == "IMPORT_NOT_IN_PROJECT":
            path = diagnostic.get("source_path")
            module = diagnostic.get("module")
            line = diagnostic.get("line")
            _require(isinstance(path, str) and bool(path.strip()),
                     "IMPORT_NOT_IN_PROJECT requires source_path")
            _require(isinstance(module, str) and bool(module.strip()),
                     "IMPORT_NOT_IN_PROJECT requires module")
            _require(isinstance(line, int) and not isinstance(line, bool)
                     and line > 0,
                     "IMPORT_NOT_IN_PROJECT requires a positive line")
            _require(diagnostic.get("status") == "UNRESOLVED_OR_EXTERNAL",
                     "IMPORT_NOT_IN_PROJECT has invalid status")

        elif typ == "IMPORT_RESOLVED_IN_SUPPORT":
            for field in ("source_path", "support_path", "module"):
                value = diagnostic.get(field)
                _require(isinstance(value, str) and bool(value.strip()),
                         f"IMPORT_RESOLVED_IN_SUPPORT requires a non-empty {field}")

            line = diagnostic.get("line")
            _require(isinstance(line, int) and not isinstance(line, bool)
                     and line > 0,
                     "IMPORT_RESOLVED_IN_SUPPORT requires a positive line")

            _require(
                diagnostic.get("status") == "RESOLVED_OUTSIDE_SELECTED_SET",
                "IMPORT_RESOLVED_IN_SUPPORT has invalid status",
            )

        elif typ == "CALL_TARGET_NOT_RESOLVED":
            path = diagnostic.get("path")
            callee = diagnostic.get("callee")
            line = diagnostic.get("line")
            _require(isinstance(path, str) and bool(path.strip()),
                     "CALL_TARGET_NOT_RESOLVED requires path")
            _require(isinstance(callee, str) and bool(callee.strip()),
                     "CALL_TARGET_NOT_RESOLVED requires callee")
            _require(isinstance(line, int) and not isinstance(line, bool)
                     and line > 0,
                     "CALL_TARGET_NOT_RESOLVED requires a positive line")
            _require(diagnostic.get("status") in {
                "TARGET_NOT_IN_PROJECT", "UNRESOLVED"
            }, "CALL_TARGET_NOT_RESOLVED has invalid status")

    return diagnostics


def validate_discovery_inputs(
    graph: dict[str, Any],
    genealogy: dict[str, Any] | None = None,
) -> tuple[dict[str, dict], list[dict], dict[str, str], dict[str, str]]:
    """Validate graph identity, endpoint integrity and discovery relations."""
    _require(isinstance(graph, dict), "Semantic graph must be an object")
    _require(
        graph.get("schema") == SEMANTIC_GRAPH_SCHEMA,
        "Unsupported semantic graph schema",
    )
    commit = graph.get("commit")
    _require(isinstance(commit, str) and bool(commit.strip()),
             "Semantic graph requires a non-empty commit")
    repository = graph.get("repository")
    _require(repository is None or isinstance(repository, str),
             "Semantic graph repository must be a string or null")

    nodes = graph.get("nodes")
    edges = graph.get("edges")
    _require(isinstance(nodes, list), "Semantic graph nodes must be a list")
    _require(isinstance(edges, list), "Semantic graph edges must be a list")
    diagnostics = _validate_diagnostics(graph.get("diagnostics"))

    node_map: dict[str, dict] = {}
    for node in nodes:
        _require(isinstance(node, dict), "Every semantic node must be an object")
        node_id = node.get("id")
        _require(isinstance(node_id, str) and bool(node_id),
                 "Every semantic node requires a non-empty id")
        _require(node_id not in node_map, f"Duplicate semantic node id: {node_id}")
        _require(node.get("type") in {"FILE", "DECLARATION", "CALL_SITE"},
                 f"Unsupported semantic node type: {node.get('type')}")
        _require(node.get("commit", commit) == commit,
                 f"Node commit does not match graph commit: {node_id}")
        if node["type"] == "DECLARATION":
            _require(node.get("declaration_id") == node_id,
                     f"Declaration identity mismatch: {node_id}")
        node_map[node_id] = node

    edge_ids: set[str] = set()
    edge_list: list[dict] = []
    for edge in edges:
        _require(isinstance(edge, dict), "Every semantic edge must be an object")
        edge_id = edge.get("id")
        _require(isinstance(edge_id, str) and bool(edge_id),
                 "Every semantic edge requires a non-empty id")
        _require(edge_id not in edge_ids, f"Duplicate semantic edge id: {edge_id}")
        edge_ids.add(edge_id)
        source = node_map.get(edge.get("source"))
        target = node_map.get(edge.get("target"))
        _require(source is not None and target is not None,
                 f"Edge references missing node: {edge_id}")
        edge_type = edge.get("type")
        status = edge.get("status", "RESOLVED")
        if edge_type == "EXPORTS":
            _require(source["type"] == "FILE" and target["type"] == "DECLARATION",
                     "EXPORTS must connect FILE to DECLARATION")
            evidence = edge.get("evidence")
            _require(isinstance(evidence, dict), "EXPORTS requires evidence")
            _require(isinstance(evidence.get("exported_name"), str)
                     and bool(evidence["exported_name"]),
                     "EXPORTS requires exported_name")
            _require(evidence.get("resolution") == "RESOLVED",
                     "EXPORTS must have resolved evidence")
            _require(evidence.get("export_kind") in _EXPORT_KINDS,
                     "EXPORTS has unsupported export_kind")
        elif edge_type == "IMPORTS":
            _require(
                edge.get("status") == "RESOLVED",
                "IMPORTS must have RESOLVED status",
            )
            _require(
                source["type"] == "FILE" and target["type"] == "FILE",
                "IMPORTS must connect FILE to FILE",
            )
            evidence = edge.get("evidence")
            _require(isinstance(evidence, dict), "IMPORTS requires evidence")
            module = evidence.get("module")
            line = evidence.get("line")
            _require(
                isinstance(module, str) and bool(module.strip()),
                "IMPORTS requires a non-empty module",
            )
            _require(
                isinstance(line, int) and not isinstance(line, bool) and line > 0,
                "IMPORTS requires a positive line",
            )
        elif edge_type == "CALLS":
            _require(source["type"] == "CALL_SITE" and target["type"] == "DECLARATION",
                     "CALLS must connect CALL_SITE to DECLARATION")
            _require(source.get("resolution") == "RESOLVED",
                     "CALLS source must be resolved")
            _require(source.get("resolved_declaration_id") == target.get("declaration_id"),
                     "CALLS target identity mismatch")
        elif edge_type == "CONTAINS_CALL":
            _require(target["type"] == "CALL_SITE",
                     "CONTAINS_CALL target must be CALL_SITE")
            _require(source["type"] in {"DECLARATION", "FILE"},
                     "CONTAINS_CALL source must be DECLARATION or FILE")
            if source["type"] == "DECLARATION":
                _require(status == "RESOLVED",
                         "Declaration caller relation must be RESOLVED")
            else:
                _require(status == "PARTIAL",
                         "File caller relation must be PARTIAL")
                evidence = edge.get("evidence")
                _require(isinstance(evidence, dict),
                         "Partial caller relation requires evidence")
                _require(evidence.get("caller_resolution") in
                         {"AMBIGUOUS", "NOT_IDENTIFIED"},
                         "Partial caller relation has invalid caller_resolution")
        # Other semantic edge types are retained but are not discovery traversal.
        edge_list.append(edge)

    # Every call site must have exactly one caller attribution record. A file
    # source is explicitly partial and must never be treated as a declaration.
    contains_by_site: dict[str, list[dict]] = defaultdict(list)
    for edge in edge_list:
        if edge.get("type") == "CONTAINS_CALL":
            contains_by_site[edge["target"]].append(edge)
    for node in node_map.values():
        if node["type"] == "CALL_SITE":
            _require(len(contains_by_site.get(node["id"], [])) == 1,
                     f"CALL_SITE requires exactly one CONTAINS_CALL edge: {node['id']}")

    # A resolved call must have exactly one CALLS edge; a non-resolved call none.
    calls_by_site: dict[str, list[dict]] = defaultdict(list)
    for edge in edge_list:
        if edge.get("type") == "CALLS":
            calls_by_site[edge["source"]].append(edge)
    for node in node_map.values():
        if node["type"] != "CALL_SITE":
            continue
        resolution = node.get("resolution")
        _require(resolution in _CALL_RESOLUTIONS,
                 f"Unsupported CALL_SITE resolution: {node.get('id')}")
        attached = calls_by_site.get(node["id"], [])
        if resolution == "RESOLVED":
            _require(len(attached) == 1,
                     f"Resolved CALL_SITE requires exactly one CALLS edge: {node['id']}")
        else:
            _require(not attached,
                     f"Non-resolved CALL_SITE cannot have CALLS edges: {node['id']}")
            if resolution == "TARGET_NOT_IN_PROJECT":
                _require(isinstance(node.get("resolved_declaration_id"), str)
                         and bool(node["resolved_declaration_id"]),
                         "TARGET_NOT_IN_PROJECT requires declaration identity")
            else:
                _require(node.get("resolved_declaration_id") is None,
                         "UNRESOLVED call cannot have declaration identity")

    genealogy_index: dict[str, str] = {}
    genealogy_status: dict[str, str] = {}
    if genealogy is not None:
        _require(isinstance(genealogy, dict), "Genealogy trace must be an object")
        _require(genealogy.get("schema") == GENEALOGY_TRACE_SCHEMA,
                 "Unsupported genealogy trace schema")
        lineage_rows = genealogy.get("lineage_index")
        _require(isinstance(lineage_rows, list),
                 "Genealogy lineage_index must be a list")
        seen_pairs: set[tuple[str, str]] = set()
        for row in lineage_rows:
            _require(isinstance(row, dict), "Genealogy index rows must be objects")
            row_commit = row.get("commit")
            declaration_id = row.get("declaration_id")
            lineage_id = row.get("lineage_id")
            _require(all(isinstance(value, str) and value for value in
                         (row_commit, declaration_id, lineage_id)),
                     "Genealogy index row has missing identity")
            pair = (row_commit, declaration_id)
            _require(pair not in seen_pairs,
                     f"Duplicate genealogy index observation: {pair}")
            seen_pairs.add(pair)
            if row_commit == commit:
                genealogy_index[declaration_id] = lineage_id
        trajectories = genealogy.get("trajectories", [])
        _require(isinstance(trajectories, list),
                 "Genealogy trajectories must be a list")
        # Ensure lineage references are real, and retain terminal state.
        lineage_state = {}
        for item in trajectories:
            _require(isinstance(item, dict), "Genealogy trajectory must be an object")
            lineage_id = item.get("lineage_id")
            status = item.get("status")
            _require(isinstance(lineage_id, str) and lineage_id,
                     "Genealogy trajectory requires lineage_id")
            _require(status in {"ACTIVE", "DELETED", "AMBIGUOUS"},
                     "Genealogy trajectory has invalid status")
            _require(lineage_id not in lineage_state,
                     f"Duplicate genealogy trajectory: {lineage_id}")
            lineage_state[lineage_id] = status
        _require(set(genealogy_index.values()).issubset(set(lineage_state)),
                 "Genealogy index references unknown lineage")
        genealogy_status = {
            declaration_id: lineage_state[lineage_id]
            for declaration_id, lineage_id in genealogy_index.items()
        }
    return node_map, edge_list, genealogy_index, genealogy_status


def _discover_capabilities_unchecked(
    graph: dict[str, Any],
    genealogy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return deterministic structural candidates for resolved exported declarations."""
    node_map, edges, genealogy_index, genealogy_status = validate_discovery_inputs(graph, genealogy)
    diagnostics = graph["diagnostics"]
    commit = graph["commit"]
    repository = graph.get("repository")

    exports = []
    caller_by_call: dict[str, list[dict]] = defaultdict(list)
    calls_by_caller: dict[str, list[dict]] = defaultdict(list)
    call_edges: dict[str, dict] = {}
    import_edges: list[dict] = []
    partial_callers: list[dict] = []
    for edge in edges:
        typ = edge.get("type")
        if typ == "EXPORTS":
            exports.append(edge)
        elif typ == "CONTAINS_CALL":
            if node_map[edge["source"]]["type"] == "DECLARATION":
                caller_by_call[edge["target"]].append(edge)
                calls_by_caller[edge["source"]].append(edge)
            else:
                partial_callers.append(edge)
        elif typ == "CALLS":
            call_edges[edge["source"]] = edge
        elif typ == "IMPORTS":
            import_edges.append(edge)

    file_nodes_by_path = {
        node.get("path"): node_id
        for node_id, node in node_map.items()
        if node.get("type") == "FILE" and isinstance(node.get("path"), str)
    }

    exports.sort(key=lambda edge: (
        node_map[edge["source"]].get("path", ""),
        edge["evidence"]["exported_name"],
        edge["target"],
        edge["id"],
    ))

    candidates: list[dict] = []
    candidate_members: dict[str, set[str]] = {}

    for export in exports:
        anchor = node_map[export["target"]]
        anchor_id = anchor["declaration_id"]
        file_node = node_map[export["source"]]
        candidate_id = _stable_capability_id(repository, commit, anchor_id)
        # One candidate per export edge: exported aliases of the same declaration
        # are represented as distinct entrypoints, so include export identity.
        export_identity = json.dumps(
            [candidate_id, export["evidence"]["exported_name"],
             file_node.get("path"), export["id"]],
            ensure_ascii=False, separators=(",", ":"),
        )
        export_digest = hashlib.sha256(export_identity.encode("utf-8")).hexdigest()[:16]
        candidate_id = f"{candidate_id}:{export_digest}"

        members: set[str] = {anchor_id}
        reached_calls: set[str] = set()
        visited: set[str] = set()
        queue = deque([anchor_id])
        uncertainties: list[dict] = []
        if export["evidence"]["export_kind"] == "UNKNOWN":
            uncertainties.append({
                "type": "EXPORT_PROVENANCE_UNKNOWN",
                "source_path": file_node.get("path"),
                "exported_name": export["evidence"]["exported_name"],
                "export_edge_id": export["id"],
            })

        dependencies: list[dict] = []
        evidence: list[dict] = [{
            "type": "RESOLVED_EXPORT",
            "edge_id": export["id"],
            "source_file_id": export["source"],
            "source_path": file_node.get("path"),
            "exported_name": export["evidence"]["exported_name"],
            "export_kind": export["evidence"]["export_kind"],
            "target_declaration_id": anchor_id,
        }]

        while queue:
            caller_id = queue.popleft()
            if caller_id in visited:
                continue
            visited.add(caller_id)
            for contains in sorted(calls_by_caller.get(caller_id, []),
                                    key=lambda item: item["id"]):
                call_id = contains["target"]
                if call_id in reached_calls:
                    continue
                reached_calls.add(call_id)
                call_node = node_map[call_id]
                call_edge = call_edges.get(call_id)
                evidence.append({
                    "type": "CALLER_CONTAINS_CALL",
                    "edge_id": contains["id"],
                    "call_site_id": call_id,
                    "caller_declaration_id": caller_id,
                })
                if call_node["resolution"] == "RESOLVED" and call_edge:
                    target_id = call_edge["target"]
                    members.add(target_id)
                    evidence.append({
                        "type": "RESOLVED_CALL",
                        "edge_id": call_edge["id"],
                        "call_site_id": call_id,
                        "target_declaration_id": target_id,
                    })
                    if target_id not in visited:
                        queue.append(target_id)
                elif call_node["resolution"] == "TARGET_NOT_IN_PROJECT":
                    dependencies.append({
                        "type": "TARGET_OUTSIDE_SELECTED_PROJECT",
                        "call_site_id": call_id,
                        "target_declaration_id": call_node.get("resolved_declaration_id"),
                        "callee": call_node.get("callee"),
                        "path": call_node.get("path"),
                        "line": call_node.get("line"),
                    })
                    uncertainties.append({
                        "type": "TARGET_NOT_IN_PROJECT",
                        "call_site_id": call_id,
                    })
                else:
                    dependencies.append({
                        "type": "UNRESOLVED_DEPENDENCY",
                        "call_site_id": call_id,
                        "callee": call_node.get("callee"),
                        "path": call_node.get("path"),
                        "line": call_node.get("line"),
                    })
                    uncertainties.append({
                        "type": "UNRESOLVED_TARGET",
                        "call_site_id": call_id,
                    })

        # Export surface diagnostics scoped to the exported file.
        for diagnostic in diagnostics:
            if (diagnostic.get("type") == "EXPORT_SURFACE_INCOMPLETE"
                    and diagnostic.get("source_path") == file_node.get("path")):
                uncertainties.append({
                    "type": "EXPORT_SURFACE_INCOMPLETE",
                    "source_path": file_node.get("path"),
                    "status": diagnostic.get("status"),
                })
            elif (
                diagnostic.get("type") == "EXPORT_TARGET_NOT_IN_PROJECT"
                and diagnostic.get("source_path") == file_node.get("path")
                and diagnostic.get("exported_name")
                    == export["evidence"]["exported_name"]
            ):
                uncertainties.append({
                    "type": "EXPORT_TARGET_NOT_IN_PROJECT",
                    "source_path": file_node.get("path"),
                    "exported_name": diagnostic.get("exported_name"),
                })
        # Import evidence is scoped to the entry file and files containing
        # declarations reached through resolved structural calls.
        reached_file_ids = {export["source"]}
        reached_paths = {file_node.get("path")}

        for declaration_id in members:
            declaration_path = node_map[declaration_id].get("path")
            if isinstance(declaration_path, str) and declaration_path:
                reached_paths.add(declaration_path)
                reached_file_id = file_nodes_by_path.get(declaration_path)
                if reached_file_id:
                    reached_file_ids.add(reached_file_id)

        reached_files = [
            {"file_id": file_id, "path": node_map[file_id].get("path")}
            for file_id in sorted(
                reached_file_ids,
                key=lambda item: (
                    node_map[item].get("path", ""),
                    item,
                ),
            )
        ]

        import_evidence: list[dict] = []

        for edge in import_edges:
            if edge["source"] not in reached_file_ids:
                continue

            source_node = node_map[edge["source"]]
            target_node = node_map[edge["target"]]
            edge_evidence = edge["evidence"]

            import_evidence.append({
                "type": "INTERNAL_IMPORT",
                "edge_id": edge["id"],
                "source_file_id": edge["source"],
                "source_path": source_node.get("path"),
                "target_file_id": edge["target"],
                "target_path": target_node.get("path"),
                "module": edge_evidence["module"],
                "line": edge_evidence["line"],
                "status": "RESOLVED",
            })

        for diagnostic in diagnostics:
            diagnostic_type = diagnostic.get("type")
            source_path = diagnostic.get("source_path")

            if source_path not in reached_paths:
                continue

            if diagnostic_type == "IMPORT_RESOLVED_IN_SUPPORT":
                record = {
                    "type": "SUPPORT_IMPORT",
                    "source_file_id": file_nodes_by_path.get(source_path),
                    "source_path": source_path,
                    "support_path": diagnostic["support_path"],
                    "module": diagnostic["module"],
                    "line": diagnostic["line"],
                    "status": diagnostic["status"],
                }
                import_evidence.append(record)
                uncertainties.append({
                    "type": "IMPORT_RESOLVED_IN_SUPPORT",
                    "source_path": diagnostic["source_path"],
                    "support_path": diagnostic["support_path"],
                    "module": diagnostic["module"],
                    "line": diagnostic["line"],
                    "status": diagnostic["status"],
                })

            elif diagnostic_type == "IMPORT_NOT_IN_PROJECT":
                record = {
                    "type": "UNRESOLVED_OR_EXTERNAL",
                    "source_file_id": file_nodes_by_path.get(source_path),
                    "source_path": source_path,
                    "module": diagnostic["module"],
                    "line": diagnostic["line"],
                    "status": diagnostic["status"],
                }
                import_evidence.append(record)
                uncertainties.append({
                    "type": "IMPORT_NOT_IN_PROJECT",
                    "source_path": diagnostic["source_path"],
                    "module": diagnostic["module"],
                    "line": diagnostic["line"],
                    "status": diagnostic["status"],
                })

        import_evidence.sort(key=lambda item: (
            item["source_path"],
            item["line"],
            item["module"],
            item["type"],
            item.get("target_path", ""),
            item.get("support_path", ""),
        ))

        members_sorted = sorted(members)
        member_genealogy = []
        for declaration_id in members_sorted:
            lineage_id = genealogy_index.get(declaration_id)
            member = node_map[declaration_id]
            lineage_state = genealogy_status.get(declaration_id)
            row = {
                "declaration_id": declaration_id,
                "name": member.get("name"),
                "qualified_name": member.get("qualified_name"),
                "kind": member.get("kind"),
                "path": member.get("path"),
                "role": "ENTRYPOINT" if declaration_id == anchor_id else "REACHABLE_MEMBER",
                "lineage_id": lineage_id,
                "lineage_status": lineage_state,
            }
            member_genealogy.append(row)
            if genealogy is None:
                uncertainties.append({
                    "type": "GENEALOGY_NOT_PROVIDED",
                    "declaration_id": declaration_id,
                })
            elif lineage_id is None:
                uncertainties.append({
                    "type": "DECLARATION_NOT_IN_GENEALOGY",
                    "declaration_id": declaration_id,
                    "commit": commit,
                })
            elif lineage_state == "AMBIGUOUS":
                uncertainties.append({
                    "type": "GENEALOGY_AMBIGUOUS",
                    "declaration_id": declaration_id,
                    "lineage_id": lineage_id,
                })
            elif lineage_state == "DELETED":
                uncertainties.append({
                    "type": "GENEALOGY_TERMINATED",
                    "declaration_id": declaration_id,
                    "lineage_id": lineage_id,
                })

        candidate_members[candidate_id] = members
        candidates.append({
            "schema": SCHEMA,
            "capability_id": candidate_id,
            "repository": repository,
            "commit": commit,
            "anchor": {
                "declaration_id": anchor_id,
                "name": anchor.get("name"),
                "qualified_name": anchor.get("qualified_name"),
                "kind": anchor.get("kind"),
                "path": anchor.get("path"),
                "source_file_id": export["source"],
                "exported_name": export["evidence"]["exported_name"],
                "export_kind": export["evidence"]["export_kind"],
            },
            "reached_files": reached_files,
            "import_evidence": import_evidence,
            "members": member_genealogy,
            "shared_dependencies": [],
            "dependencies": sorted(dependencies,
                                   key=lambda item: (item["call_site_id"], item["type"])),
            "genealogy": {
                "schema": GENEALOGY_TRACE_SCHEMA if genealogy is not None else None,
                "commit": commit,
                "status": "AVAILABLE" if genealogy is not None else "NOT_PROVIDED",
                "members": [
                    {"declaration_id": row["declaration_id"],
                     "lineage_id": row["lineage_id"]}
                    for row in member_genealogy
                ],
            },
            "evidence": sorted(evidence, key=lambda item: (
                item["type"], item.get("edge_id", ""), item.get("call_site_id", "")
            )),
            "uncertainties": uncertainties,
            "reconstruction_requirements": [
                "VERIFY_RUNTIME_BEHAVIOR",
                "VERIFY_EXTERNAL_DEPENDENCIES",
                "VERIFY_BUILD_AND_TEST_REQUIREMENTS",
                "ASSESS_AUTONOMY_AND_RECONSTRUCTION_BOUNDARIES",
            ],
            "production_readiness": "NO_GREEN",
        })

    # Shared dependencies are the intersection of reachability across candidates.
    membership: dict[str, list[str]] = defaultdict(list)
    for candidate_id, members in candidate_members.items():
        for declaration_id in members:
            membership[declaration_id].append(candidate_id)
    for candidate in candidates:
        shared = []
        for member in candidate["members"]:
            owners = sorted(membership[member["declaration_id"]])
            if len(owners) > 1 and member["declaration_id"] != candidate["anchor"]["declaration_id"]:
                shared.append({
                    "declaration_id": member["declaration_id"],
                    "candidate_ids": owners,
                    "classification": "SHARED_DEPENDENCY",
                })
                member["role"] = "SHARED_DEPENDENCY"
        candidate["shared_dependencies"] = shared
        candidate["members"] = sorted(
            candidate["members"], key=lambda item: item["declaration_id"]
        )
        candidate["uncertainties"] = sorted(
            candidate["uncertainties"],
            key=lambda item: (
                item["type"],
                item.get("source_path", ""),
                item.get("module", ""),
                item.get("line", 0),
                item.get("call_site_id", ""),
                item.get("declaration_id", ""),
            ),
        )

    return {
        "schema": "ARE_CAPABILITY_DISCOVERY_0.1",
        "repository": repository,
        "commit": commit,
        "candidates": candidates,
        "unattributed_exports": [
            {
                "source_path": diagnostic["source_path"],
                "exported_name": diagnostic["exported_name"],
                "target_declaration_id": diagnostic.get("target_declaration_id"),
                "target_symbol_id": diagnostic.get("target_symbol_id"),
                "resolution": diagnostic["resolution"],
                "export_kind": diagnostic["export_kind"],
                "classification": diagnostic["type"],
                "attribution": "NOT_ASSIGNED_TO_CANDIDATE",
            }
            for diagnostic in diagnostics
            if diagnostic["type"] in {
                "EXPORT_TARGET_NOT_IN_PROJECT",
                "EXPORT_TARGET_UNKNOWN",
            }
        ],
        "unattributed_calls": [
            {
                "call_site_id": edge["target"],
                "source_file_id": edge["source"],
                "source_path": node_map[edge["source"]].get("path"),
                "caller_resolution": edge.get("evidence", {}).get("caller_resolution"),
                "classification": (
                    "CALLER_AMBIGUOUS"
                    if edge.get("evidence", {}).get("caller_resolution") == "AMBIGUOUS"
                    else "CALLER_NOT_IDENTIFIED"
                ),
                "attribution": "NOT_ASSIGNED_TO_CANDIDATE",
                "evidence_edge_id": edge["id"],
            }
            for edge in sorted(partial_callers, key=lambda item: item["id"])
        ],
        "summary": {
            "candidates": len(candidates),
            "memberships": sum(len(item["members"]) for item in candidates),
            "shared_dependencies": sum(len(item["shared_dependencies"])
                                       for item in candidates),
        },
        "production_readiness": "NO_GREEN",
    }


def discover_capabilities(
    graph: dict[str, Any],
    genealogy: dict[str, Any] | None = None,
    *,
    provenance_validator: GitProvenanceValidator,
) -> dict[str, Any]:
    """Discover candidates only from graph and genealogy evidence revalidated in Git."""
    from .genealogy import _validate_graph_git_provenance

    _validate_graph_git_provenance(graph, provenance_validator)
    graph_commit = graph["commit"]
    graph_identity = provenance_validator.identity.identity_sha256

    if genealogy is not None:
        if not isinstance(genealogy, dict):
            raise ValueError("Genealogy trace must be an object")
        commits = genealogy.get("commits")
        if not isinstance(commits, list) or len(commits) < 2:
            raise GitProvenanceError("Genealogy requires a validated commit sequence")
        if commits[-1] != graph_commit:
            raise GitProvenanceError("Genealogy final commit does not match capability graph")
        if genealogy.get("repository_identity") != graph_identity:
            raise GitProvenanceError("Genealogy repository identity mismatch")
        actual_sequence = provenance_validator.validate_sequence(commits)
        canonical_commits = [item["commit"] for item in actual_sequence["commits"]]
        if commits != canonical_commits:
            raise GitProvenanceError("Genealogy commits are not canonical full object IDs")
        if genealogy.get("git_sequence_provenance") != actual_sequence:
            raise GitProvenanceError("Genealogy sequence evidence does not match Git")
        if genealogy.get("git_commit_provenance") != actual_sequence["commits"]:
            raise GitProvenanceError("Genealogy commit evidence does not match Git")

    result = _discover_capabilities_unchecked(graph, genealogy)
    graph_provenance = graph["git_provenance"]
    genealogy_provenance = (
        genealogy["git_sequence_provenance"] if genealogy is not None else None
    )

    result["git_provenance"] = copy.deepcopy(graph_provenance)
    result["repository_identity"] = graph_identity
    result["genealogy_git_sequence_provenance"] = copy.deepcopy(
        genealogy_provenance
    )

    for candidate in result["candidates"]:
        candidate["git_provenance"] = copy.deepcopy(graph_provenance)
        candidate["repository_identity"] = graph_identity
        candidate["genealogy_git_sequence_provenance"] = copy.deepcopy(
            genealogy_provenance
        )
        candidate["production_readiness"] = "NO_GREEN"
    result["production_readiness"] = "NO_GREEN"
    return result




# Explicit alias for callers that prefer the phase name.
discover_capability_candidates = discover_capabilities
