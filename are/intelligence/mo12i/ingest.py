from __future__ import annotations
from pathlib import Path
from typing import Any
from .util import load_json, sha256_file, stable_id


REPORT_NAMES = {
    'CAPABILITY-INTELLIGENCE-001.json': 'capability_intelligence',
    'POLYGLOT-CORE-GITHUB-004.json': 'polyglot',
    'ARE-FORENSICS-004-RECHECK.json': 'forensics',
}

def detect_report(path: Path, raw: Any) -> dict:
    filename_type = REPORT_NAMES.get(path.name)
    top_keys = sorted(raw.keys()) if isinstance(raw, dict) else []

    # Structural recognition: MO-12G Capability Evidence Graph.
    graph_schema = "ARE_CAPABILITY_EVIDENCE_GRAPH_0.1.1"
    graph_required = {
        "schema", "tool_version", "generated_at", "summary",
        "reports", "nodes", "edges", "issues", "limitations"
    }

    is_graph_signature = (
        isinstance(raw, dict)
        and raw.get("schema") == graph_schema
        and graph_required.issubset(raw.keys())
    )

    graph_errors = []
    if is_graph_signature:
        if not isinstance(raw.get("summary"), dict):
            graph_errors.append("summary_not_object")
        if not isinstance(raw.get("reports"), list):
            graph_errors.append("reports_not_list")
        if not isinstance(raw.get("nodes"), list):
            graph_errors.append("nodes_not_list")
        if not isinstance(raw.get("edges"), list):
            graph_errors.append("edges_not_list")
        if not isinstance(raw.get("issues"), list):
            graph_errors.append("issues_not_list")
        if not isinstance(raw.get("limitations"), list):
            graph_errors.append("limitations_not_list")

        summary = raw.get("summary")
        if isinstance(summary, dict):
            for field, actual in (
                ("reports_processed", len(raw.get("reports", []))
                 if isinstance(raw.get("reports"), list) else None),
                ("nodes", len(raw.get("nodes", []))
                 if isinstance(raw.get("nodes"), list) else None),
                ("edges", len(raw.get("edges", []))
                 if isinstance(raw.get("edges"), list) else None),
                ("issues", len(raw.get("issues", []))
                 if isinstance(raw.get("issues"), list) else None),
            ):
                if actual is not None and summary.get(field) != actual:
                    graph_errors.append(f"summary_count_mismatch:{field}")

        if not graph_errors:
            report_type = "capability_evidence_graph"
            status = "DETECTED"
            basis = "structural_schema_signature"
        else:
            report_type = "capability_evidence_graph"
            status = "INVALID"
            basis = "structural_schema_signature_with_validation_errors"

    elif filename_type:
        report_type = filename_type
        status = "DETECTED"
        basis = "known_filename"

    else:
        report_type = "unknown"
        status = "AMBIGUOUS"
        basis = "filename_unknown; schema inspection required"

    return {
        "report_type": report_type,
        "detection_status": status,
        "top_level_keys": top_keys,
        "source_file": path.name,
        "source_sha256": sha256_file(path),
        "detection_basis": basis,
        "schema_validation_errors": graph_errors,
    }

def ingest_report(path: Path) -> dict:
    raw = load_json(path)
    detection = detect_report(path, raw)
    source = {'source_id': stable_id('src', {'name': path.name, 'sha256': detection['source_sha256']}),
              'source_name': path.name, 'source_sha256': detection['source_sha256'],
              'size_bytes': path.stat().st_size, 'source_status': 'REGISTERED',
              'verification_status': 'HASHED_LOCAL_CONTENT', 'raw_preserved': True}
    return {'source': source, 'detection': detection, 'raw': raw,
            'adapter_status': 'RAW_PRESERVED' if detection['detection_status'] == 'DETECTED' else 'SCHEMA_REVIEW_REQUIRED'}
