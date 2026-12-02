from __future__ import annotations
from datetime import datetime
from .util import stable_id


ALLOWED_TRANSITIONS = {
    'OBSERVED': {'ACTIVE', 'UNVERIFIED', 'DISPUTED'},
    'ACTIVE': {'DEGRADED', 'POTENTIALLY_MISSING', 'SUPERSEDED', 'FROZEN', 'DISPUTED'},
    'DEGRADED': {'ACTIVE', 'POTENTIALLY_MISSING', 'DISPUTED'},
    'UNVERIFIED': {'ACTIVE', 'DEGRADED', 'POTENTIALLY_MISSING', 'DISPUTED'},
    'POTENTIALLY_MISSING': {'ACTIVE', 'MISSING_CONFIRMED', 'DISPUTED'},
    'MISSING_CONFIRMED': {'RECOVERED', 'DISPUTED'},
    'RECOVERED': {'ACTIVE', 'DEGRADED', 'DISPUTED'},
    'SUPERSEDED': {'DISPUTED'}, 'FROZEN': {'DISPUTED'}, 'DISPUTED': set(),
}

def transition_allowed(previous: str, current: str, evidence_ids: list[str], human_authorized: bool=False,
                     evidence_registry: dict | None = None) -> tuple[bool, str]:
    if current not in ALLOWED_TRANSITIONS.get(previous, set()):
        return False, 'transition_not_in_state_machine'
    if current in {'ACTIVE', 'MISSING_CONFIRMED', 'RECOVERED', 'SUPERSEDED', 'FROZEN'}:
        if not evidence_ids:
            return False, 'evidence_required'
        if evidence_registry is not None:
            missing = [eid for eid in evidence_ids if eid not in evidence_registry]
            if missing:
                return False, 'evidence_reference_missing'
            invalid = [eid for eid in evidence_ids if evidence_registry[eid].get('status') not in {'VALID', 'VERIFIED'}]
            if invalid:
                return False, 'evidence_not_validated'
    if current == 'FROZEN' and not human_authorized:
        return False, 'human_freeze_authorization_required'
    return True, 'accepted_by_rules_candidate'

def event(capability_id: str, event_type: str, evidence_ids=None, event_time=None, temporal_precision='UNKNOWN', details=None) -> dict:
    evidences = sorted(set(evidence_ids or []))
    detail = details or {}
    payload = {'capability_id': capability_id, 'event_type': event_type, 'event_time': event_time,
               'details': detail, 'evidence_ids': evidences}
    return {'event_id': stable_id('evt', payload), 'capability_id': capability_id,
            'event_type': event_type, 'event_time': event_time, 'recorded_at': None,
            'temporal_precision': temporal_precision, 'evidence_ids': evidences,
            'details': detail, 'status': 'PROPOSED'}

def _parse_time(value):
    if not isinstance(value, str): return None, 'INVALID'
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return parsed, 'VALID'
    except ValueError:
        return None, 'INVALID'

def project_events(events: list[dict]) -> dict:
    known, unknown, invalid = [], [], []
    for e in events:
        t = e.get('event_time')
        if not t:
            unknown.append(e)
            continue
        parsed, status = _parse_time(t)
        if status == 'VALID':
            known.append((parsed, e))
        else:
            invalid.append(e)
    known.sort(key=lambda pair: pair[0])
    return {'known_time_events': [e for _, e in known], 'unknown_time_events': unknown,
            'invalid_time_events': invalid, 'projection_status': 'PARTIAL' if unknown or invalid else 'RECONSTRUCTED'}
