from __future__ import annotations
from pathlib import PurePosixPath
from .util import stable_id



def comparability(previous: dict, current: dict) -> dict:
    checks = []
    fields = ['repository_id', 'scope_fingerprint', 'scanner_name', 'scanner_version', 'scan_config_fingerprint']
    for field in fields:
        a, b = previous.get(field), current.get(field)
        status = 'MATCH' if a is not None and b is not None and a == b else ('UNKNOWN' if a is None or b is None else 'MISMATCH')
        checks.append({'field': field, 'previous': a, 'current': b, 'status': status})
    mismatches = [x for x in checks if x['status'] == 'MISMATCH']
    unknowns = [x for x in checks if x['status'] == 'UNKNOWN']
    status = 'NON_COMPARABLE' if mismatches else ('PENDING' if unknowns else 'COMPARABLE')
    return {'status': status, 'checks': checks, 'limitations': [x['field'] for x in unknowns + mismatches]}

def _index_files(files):
    indexed, duplicates = {}, []
    for f in files:
        if not f.get('path'):
            duplicates.append({'reason': 'missing_path', 'record': f})
            continue
        path = str(PurePosixPath(f['path']))
        if path in indexed:
            duplicates.append({'reason': 'duplicate_path', 'path': path, 'records': [indexed[path], f]})
            continue
        indexed[path] = f
    return indexed, duplicates

def file_delta(previous_files: list[dict], current_files: list[dict], gate: dict) -> dict:
    empty = {'added': [], 'modified': [], 'unchanged': [], 'possibly_removed': [], 'unknown': []}
    if gate['status'] != 'COMPARABLE':
        return {'status': gate['status'], **empty, 'anomalies': [], 'unknown': ['comparison_blocked_by_gate']}
    old, old_anomalies = _index_files(previous_files)
    new, new_anomalies = _index_files(current_files)
    added, modified, unchanged, removed, unknown = [], [], [], [], []
    for p, nf in new.items():
        if p not in old:
            added.append({'path': p, 'classification': 'ADDED'})
        else:
            oh, nh = old[p].get('sha256'), nf.get('sha256')
            if oh and nh:
                if oh == nh: unchanged.append({'path': p, 'classification': 'UNCHANGED_CONTENT'})
                else: modified.append({'path': p, 'classification': 'MODIFIED_CANDIDATE'})
            else:
                unknown.append({'path': p, 'classification': 'UNKNOWN_HASH_MISSING', 'previous_sha256': oh, 'current_sha256': nh})
    for p in old:
        if p not in new: removed.append({'path': p, 'classification': 'POSSIBLY_REMOVED'})
    anomalies = old_anomalies + new_anomalies
    if anomalies:
        unknown.append({'classification': 'INDEXING_ANOMALIES', 'count': len(anomalies)})
    return {'status': gate['status'], 'added': added, 'modified': modified, 'unchanged': unchanged,
            'possibly_removed': removed, 'unknown': unknown, 'anomalies': anomalies}

def make_delta(previous_id: str, current_id: str, subject: str, delta_type: str, evidence_ids=None) -> dict:
    evidences = sorted(set(evidence_ids or []))
    payload = {'previous': previous_id, 'current': current_id, 'subject': subject, 'type': delta_type, 'evidence_ids': evidences}
    return {'delta_id': stable_id('delta', payload), 'previous_subject_id': previous_id,
            'current_subject_id': current_id, 'subject': subject, 'delta_type': delta_type,
            'evidence_ids': evidences, 'status': 'PROPOSED'}
