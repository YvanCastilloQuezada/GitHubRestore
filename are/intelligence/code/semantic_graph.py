from __future__ import annotations
import copy

import hashlib
import json
import re
from collections import defaultdict
from typing import Any


SCHEMA = "ARE_CODE_SEMANTIC_GRAPH_0.2"


def _stable_id(kind: str, value: str) -> str:
    digest = hashlib.sha256(
        f"{kind}:{value}".encode("utf-8")
    ).hexdigest()
    return f"{kind}:{digest[:24]}"


def validate_semantic_graph(nodes: list[dict], edges: list[dict]) -> None:
    """Reject structurally invalid semantic graphs."""

    node_map = {node.get("id"): node for node in nodes}

    if None in node_map:
        raise ValueError("Graph contains a node without identity")

    if len(node_map) != len(nodes):
        raise ValueError("Graph contains duplicate node identities")

    edge_ids = [edge.get("id") for edge in edges]
    if None in edge_ids or len(edge_ids) != len(set(edge_ids)):
        raise ValueError("Graph contains missing or duplicate edge identities")

    outgoing_calls: dict[str, list[dict]] = defaultdict(list)

    for edge in edges:
        source = node_map.get(edge.get("source"))
        target = node_map.get(edge.get("target"))

        if source is None or target is None:
            raise ValueError(
                f"Edge references missing node: {edge.get('id')}"
            )

        if edge.get("type") == "EXPORTS":
            if source.get("type") != "FILE":
                raise ValueError("EXPORTS source must be a FILE")
            if target.get("type") != "DECLARATION":
                raise ValueError("EXPORTS target must be a DECLARATION")
            evidence = edge.get("evidence")
            if not isinstance(evidence, dict):
                raise ValueError("EXPORTS edge requires evidence")
            if not isinstance(evidence.get("exported_name"), str) or not evidence["exported_name"]:
                raise ValueError("EXPORTS edge requires exported name")
            if evidence.get("resolution") != "RESOLVED":
                raise ValueError("EXPORTS edge must have resolved target")
            if evidence.get("export_kind") not in {
                "DIRECT_EXPORT", "RE_EXPORT", "STAR_RE_EXPORT", "UNKNOWN"
            }:
                raise ValueError("EXPORTS edge has unsupported export kind")
            continue

        if edge.get("type") == "IMPORTS":
            if edge.get("status") != "RESOLVED":
                raise ValueError("IMPORTS edge must have RESOLVED status")
            if source.get("type") != "FILE":
                raise ValueError("IMPORTS source must be a FILE")
            if target.get("type") != "FILE":
                raise ValueError("IMPORTS target must be a FILE")

            evidence = edge.get("evidence")
            if not isinstance(evidence, dict):
                raise ValueError("IMPORTS edge requires evidence")

            module = evidence.get("module")
            line = evidence.get("line")

            if not isinstance(module, str) or not module.strip():
                raise ValueError("IMPORTS edge requires a non-empty module")
            if (
                not isinstance(line, int)
                or isinstance(line, bool)
                or line <= 0
            ):
                raise ValueError("IMPORTS edge requires a positive line")
            continue

        if edge.get("type") != "CALLS":
            continue

        if source.get("type") != "CALL_SITE":
            raise ValueError("CALLS source must be a CALL_SITE")

        if target.get("type") != "DECLARATION":
            raise ValueError("CALLS target must be a DECLARATION")

        declaration_id = source.get("resolved_declaration_id")

        if not declaration_id:
            raise ValueError(
                "CALLS edge without resolved declaration identity"
            )

        if declaration_id != target.get("declaration_id"):
            raise ValueError(
                "CALLS declaration identity does not match target"
            )

        if source.get("resolution") != "RESOLVED":
            raise ValueError(
                "CALLS edge belongs to a non-resolved call site"
            )

        outgoing_calls.setdefault(source["id"], []).append(edge)

    for node in nodes:
        if node.get("type") != "CALL_SITE":
            continue

        attached = outgoing_calls.get(node["id"], [])
        resolution = node.get("resolution")
        declaration_id = node.get("resolved_declaration_id")

        if resolution not in {
            "RESOLVED",
            "TARGET_NOT_IN_PROJECT",
            "UNRESOLVED",
        }:
            raise ValueError("CALL_SITE has unsupported resolution state")

        if resolution == "RESOLVED":
            if not declaration_id:
                raise ValueError(
                    "RESOLVED call site requires declaration identity"
                )
            if len(attached) != 1:
                raise ValueError(
                    "RESOLVED call site must have exactly one CALLS edge"
                )

        elif resolution == "TARGET_NOT_IN_PROJECT":
            if not declaration_id:
                raise ValueError(
                    "TARGET_NOT_IN_PROJECT requires declaration identity"
                )
            if attached:
                raise ValueError(
                    "Non-resolved call site cannot have CALLS edges"
                )

        else:
            if declaration_id is not None:
                raise ValueError(
                    "UNRESOLVED call site cannot have declaration identity"
                )
            if attached:
                raise ValueError(
                    "Non-resolved call site cannot have CALLS edges"
                )


def _validate_project_provenance(
    project: dict[str, Any],
    commit: str,
) -> dict[str, Any]:
    """Validate the canonical TypeScript project and its Git evidence."""

    if project.get("schema") != "ARE_TYPESCRIPT_PROJECT_0.4":
        raise ValueError("Unsupported TypeScript project schema")

    provenance = project.get("git_provenance")
    if not isinstance(provenance, dict):
        raise ValueError("Verified Git provenance is required")

    if provenance.get("schema") != "ARE_GIT_PROJECT_PROVENANCE_0.1":
        raise ValueError("Unsupported Git project provenance schema")

    if provenance.get("status") != "VERIFIED":
        raise ValueError("Git project provenance is not VERIFIED")

    if provenance.get("production_readiness") != "NO_GREEN":
        raise ValueError("Git provenance must remain NO_GREEN")

    identity = provenance.get("repository_identity")
    if not isinstance(identity, dict):
        raise ValueError("Repository identity evidence is required")

    if identity.get("schema") != "ARE_GIT_REPOSITORY_IDENTITY_0.1":
        raise ValueError("Unsupported Git repository identity schema")

    common_dir = identity.get("common_dir")
    if not isinstance(common_dir, str) or not common_dir.strip():
        raise ValueError("Git repository common_dir is required")

    object_format = identity.get("object_format")
    object_lengths = {"sha1": 40, "sha256": 64}
    expected_length = object_lengths.get(object_format)
    if expected_length is None:
        raise ValueError("Unsupported Git object format")

    identity_sha256 = identity.get("identity_sha256")
    if (
        not isinstance(identity_sha256, str)
        or re.fullmatch(r"[0-9a-f]{64}", identity_sha256) is None
    ):
        raise ValueError("Invalid Git repository identity hash")

    commit_evidence = provenance.get("commit")
    if not isinstance(commit_evidence, dict):
        raise ValueError("Git commit evidence is required")

    if commit_evidence.get("commit") != commit:
        raise ValueError("Git provenance commit does not match project commit")

    if commit_evidence.get("repository_identity") != identity_sha256:
        raise ValueError("Git commit repository identity mismatch")

    if (
        not isinstance(commit, str)
        or re.fullmatch(r"[0-9a-f]{%d}" % expected_length, commit) is None
    ):
        raise ValueError("Invalid project Git commit ID")

    parents = commit_evidence.get("parents")
    if not isinstance(parents, list):
        raise ValueError("Git commit parents must be a list")

    for parent in parents:
        if (
            not isinstance(parent, str)
            or re.fullmatch(
                r"[0-9a-f]{%d}" % expected_length,
                parent,
            ) is None
        ):
            raise ValueError("Invalid Git parent commit ID")

    return copy.deepcopy(provenance)


def build_semantic_graph(project: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(project, dict):
        raise ValueError("TypeScript project must be an object")

    if project.get("schema") != "ARE_TYPESCRIPT_PROJECT_0.4":
        raise ValueError("Unsupported TypeScript project schema")

    commit = project.get("commit")
    if not commit:
        raise ValueError("Project commit is required")

    git_provenance = _validate_project_provenance(project, commit)

    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    diagnostics: list[dict] = []
    support_paths = set(project.get("support_paths", []))

    file_nodes: dict[str, str] = {}
    declarations_by_id: dict[str, str] = {}
    declarations_by_location: dict[tuple[str, str], list[str]] = defaultdict(list)

    def add_node(node_id: str, data: dict) -> None:
        if node_id in nodes:
            raise ValueError(f"Duplicate semantic node: {node_id}")
        nodes[node_id] = data

    def add_edge(edge_type: str, source: str, target: str,
                 evidence: dict, status: str = "RESOLVED") -> None:
        edge_id = _stable_id(
            "edge",
            json.dumps(
                [commit, edge_type, source, target, evidence],
                sort_keys=True,
                ensure_ascii=False,
            ),
        )
        edges.append({
            "id": edge_id,
            "type": edge_type,
            "source": source,
            "target": target,
            "status": status,
            "evidence": evidence,
        })

    for file in project.get("files", []):
        path = file["path"]
        file_id = _stable_id("file", f"{commit}:{path}")
        file_nodes[path] = file_id

        add_node(file_id, {
            "id": file_id,
            "type": "FILE",
            "path": path,
            "commit": commit,
        })

    for file in project.get("files", []):
        path = file["path"]
        file_id = file_nodes[path]

        for symbol in file.get("symbols", []):
            semantic = symbol.get("semantic_symbol")
            location = (
                path,
                symbol.get("qualified_name", symbol["name"]),
            )

            declaration_id = symbol.get("declaration_id")
            if not declaration_id:
                raise ValueError(
                    f"Declaration without TypeChecker identity: {path}:"
                    f"{symbol.get('qualified_name', symbol['name'])}"
                )

            if declaration_id in declarations_by_id:
                raise ValueError(
                    f"Duplicate declaration identity: {declaration_id}"
                )

            declarations_by_id[declaration_id] = declaration_id

            add_node(declaration_id, {
                "id": declaration_id,
                "type": "DECLARATION",
                "name": symbol["name"],
                "qualified_name": symbol.get("qualified_name"),
                "kind": symbol["kind"],
                "path": path,
                "line": symbol["line"],
                "semantic_symbol": semantic,
                "symbol_id": symbol.get("symbol_id"),
                "declaration_id": declaration_id,
                "declaration_file": symbol.get("declaration_file"),
                "declaration_start": symbol.get("declaration_start"),
                "declaration_end": symbol.get("declaration_end"),
                "declaration_kind": symbol.get("declaration_kind"),
                "declaration_fingerprint": symbol.get(
                    "declaration_fingerprint"
                ),
                "declaration_shape_fingerprint": symbol.get(
                    "declaration_shape_fingerprint"
                ),
                "declaration_rename_fingerprint": symbol.get(
                    "declaration_rename_fingerprint"
                ),
                "commit": commit,
            })

            declarations_by_location[location].append(declaration_id)

            add_edge(
                "DECLARES",
                file_id,
                declaration_id,
                {"path": path, "line": symbol["line"]},
            )

    for file in project.get("files", []):
        source_path = file["path"]
        source_file_id = file_nodes[source_path]

        for exported in file.get("exports", []):
            target_declaration_id = exported.get("target_declaration_id")
            target_id = declarations_by_id.get(target_declaration_id)
            if target_id:
                if exported["resolution"] != "RESOLVED":
                    raise ValueError(
                        "Resolved semantic export has inconsistent resolution state"
                    )
                add_edge(
                    "EXPORTS",
                    source_file_id,
                    target_id,
                    {
                        "exported_name": exported["exported_name"],
                        "export_kind": exported["export_kind"],
                        "target_symbol_id": exported.get("target_symbol_id"),
                        "resolution": exported["resolution"],
                    },
                )
            else:
                resolution = exported["resolution"]
                if resolution == "RESOLVED":
                    raise ValueError(
                        "Resolved export target is missing from semantic declarations"
                    )
                diagnostic_type = (
                    "EXPORT_TARGET_UNKNOWN"
                    if resolution == "UNKNOWN"
                    else "EXPORT_TARGET_NOT_IN_PROJECT"
                )
                diagnostics.append({
                    "type": diagnostic_type,
                    "source_path": source_path,
                    "exported_name": exported["exported_name"],
                    "target_declaration_id": target_declaration_id,
                    "target_symbol_id": exported.get("target_symbol_id"),
                    "resolution": resolution,
                    "export_kind": exported["export_kind"],
                })

        if file.get("export_resolution") != "RESOLVED":
            diagnostics.append({
                "type": "EXPORT_SURFACE_INCOMPLETE",
                "source_path": source_path,
                "status": file.get("export_resolution"),
            })

        for imported in file.get("imports", []):
            target_path = imported.get("resolved_path")
            target_file_id = file_nodes.get(target_path)

            if target_file_id:
                add_edge(
                    "IMPORTS",
                    source_file_id,
                    target_file_id,
                    {
                        "module": imported["module"],
                        "line": imported["line"],
                    },
                )
            elif target_path in support_paths:
                diagnostics.append({
                    "type": "IMPORT_RESOLVED_IN_SUPPORT",
                    "source_path": source_path,
                    "support_path": target_path,
                    "module": imported["module"],
                    "line": imported["line"],
                    "status": "RESOLVED_OUTSIDE_SELECTED_SET",
                })
            else:
                diagnostics.append({
                    "type": "IMPORT_NOT_IN_PROJECT",
                    "source_path": source_path,
                    "module": imported["module"],
                    "line": imported["line"],
                    "status": "UNRESOLVED_OR_EXTERNAL",
                })

        for call in file.get("calls", []):
            semantic = call.get("resolved_symbol")
            resolved_declaration_id = call.get("resolved_declaration_id")
            target_id = declarations_by_id.get(resolved_declaration_id)
            targets = [target_id] if target_id else []

            caller_candidates = declarations_by_location.get(
                (source_path, call.get("caller", "")), []
            )

            call_id = _stable_id(
                "call",
                f"{commit}:{source_path}:{call['line']}:"
                f"{call.get('column', 0)}:{call['callee']}",
            )

            if target_id:
                resolution = "RESOLVED"
            elif resolved_declaration_id:
                resolution = "TARGET_NOT_IN_PROJECT"
            else:
                resolution = "UNRESOLVED"

            add_node(call_id, {
                "id": call_id,
                "type": "CALL_SITE",
                "callee": call["callee"],
                "caller": call.get("caller"),
                "path": source_path,
                "line": call["line"],
                "column": call.get("column"),
                "semantic_symbol": semantic,
                "resolved_symbol_id": call.get("resolved_symbol_id"),
                "resolved_declaration_id": resolved_declaration_id,
                "resolution": (
                    "RESOLVED" if target_id else
                    "TARGET_NOT_IN_PROJECT" if resolved_declaration_id else
                    "UNRESOLVED"
                ),
                "commit": commit,
            })

            if len(caller_candidates) == 1:
                add_edge(
                    "CONTAINS_CALL",
                    caller_candidates[0],
                    call_id,
                    {"path": source_path, "line": call["line"]},
                )
            else:
                add_edge(
                    "CONTAINS_CALL",
                    source_file_id,
                    call_id,
                    {
                        "path": source_path,
                        "line": call["line"],
                        "caller_resolution": (
                            "AMBIGUOUS" if caller_candidates
                            else "NOT_IDENTIFIED"
                        ),
                    },
                    "PARTIAL",
                )

            if resolution == "RESOLVED":
                add_edge(
                    "CALLS",
                    call_id,
                    targets[0],
                    {
                        "path": source_path,
                        "line": call["line"],
                        "callee": call["callee"],
                        "semantic_symbol": semantic,
                    },
                )
            else:
                diagnostics.append({
                    "type": "CALL_TARGET_NOT_RESOLVED",
                    "path": source_path,
                    "line": call["line"],
                    "callee": call["callee"],
                    "semantic_symbol": semantic,
                    "status": resolution,
                })

    validate_semantic_graph(list(nodes.values()), edges)

    unresolved_calls = sum(
        1 for node in nodes.values()
        if node["type"] == "CALL_SITE"
        and node["resolution"] != "RESOLVED"
    )

    return {
        "schema": SCHEMA,
        "version": "0.2.0",
        "repository": project.get("repository"),
        "commit": commit,
        "git_provenance": git_provenance,
        "nodes": list(nodes.values()),
        "edges": edges,
        "diagnostics": diagnostics,
        "summary": {
            "files": len(file_nodes),
            "declarations": sum(
                1 for n in nodes.values()
                if n["type"] == "DECLARATION"
            ),
            "call_sites": sum(
                1 for n in nodes.values()
                if n["type"] == "CALL_SITE"
            ),
            "resolved_calls": sum(
                1 for n in nodes.values()
                if n["type"] == "CALL_SITE"
                and n["resolution"] == "RESOLVED"
            ),
            "unresolved_calls": unresolved_calls,
            "exports": sum(1 for edge in edges if edge["type"] == "EXPORTS"),
            "edges": len(edges),
        },
        "production_readiness": "NO_GREEN",
    }
