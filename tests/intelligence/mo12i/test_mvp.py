import unittest
from are.intelligence.mo12i.compare import comparability, file_delta, make_delta
from are.intelligence.mo12i.evolution import transition_allowed, event, project_events


class MVPTests(unittest.TestCase):
    def good_gate(self):
        d = dict(repository_id='r', scope_fingerprint='s', scanner_name='x', scanner_version='1', scan_config_fingerprint='c')
        return comparability(d, d)
    def test_gate_pending_when_metadata_missing(self): self.assertEqual(comparability({}, {})['status'], 'PENDING')
    def test_gate_noncomparable_on_mismatch(self): self.assertEqual(comparability({'repository_id':'r1'}, {'repository_id':'r2'})['status'], 'NON_COMPARABLE')
    def test_delta_blocked_when_not_comparable(self):
        d = file_delta([{'path':'a'}], [{'path':'b'}], {'status':'PENDING'})
        self.assertEqual(d['status'], 'PENDING'); self.assertEqual(d['possibly_removed'], [])
    def test_missing_hash_is_unknown_not_modified(self):
        d = file_delta([{'path':'a','sha256':None}], [{'path':'a','sha256':'x'}], self.good_gate())
        self.assertEqual(d['unknown'][0]['classification'], 'UNKNOWN_HASH_MISSING'); self.assertEqual(d['modified'], [])
    def test_duplicate_path_reported(self):
        d = file_delta([{'path':'a','sha256':'1'},{'path':'a','sha256':'2'}], [{'path':'a','sha256':'1'}], self.good_gate())
        self.assertTrue(d['anomalies']); self.assertEqual(d['unknown'][0]['classification'], 'INDEXING_ANOMALIES')
    def test_evidence_registry_validation(self):
        self.assertFalse(transition_allowed('POTENTIALLY_MISSING','MISSING_CONFIRMED',['fake'],evidence_registry={})[0])
        self.assertTrue(transition_allowed('POTENTIALLY_MISSING','MISSING_CONFIRMED',['e1'],evidence_registry={'e1':{'status':'VERIFIED'}})[0])
    def test_freeze_requires_authority(self):
        self.assertFalse(transition_allowed('ACTIVE','FROZEN',['e1'])[0]); self.assertTrue(transition_allowed('ACTIVE','FROZEN',['e1'],True)[0])
    def test_event_id_includes_evidence(self):
        self.assertNotEqual(event('c','A',['e1'])['event_id'], event('c','A',['e2'])['event_id'])
    def test_unknown_and_invalid_time_preserved(self):
        p = project_events([event('c','A'), event('c','B',event_time='2026-01-01'), event('c','C',event_time='not-a-date')])
        self.assertEqual(len(p['unknown_time_events']),1); self.assertEqual(len(p['invalid_time_events']),1)
    def test_delta_evidence_order_canonical(self):
        self.assertEqual(make_delta('p','c','s','M',['b','a'])['delta_id'], make_delta('p','c','s','M',['a','b'])['delta_id'])
if __name__ == '__main__': unittest.main()
