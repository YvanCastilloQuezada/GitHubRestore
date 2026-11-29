#!/usr/bin/env python3
"""Synthetic tests for ARE F1.12 acquisition policy; never scans real source roots."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT=Path(__file__).parents[1]/'acquisition'/'are-source-acquire.py'
spec=importlib.util.spec_from_file_location('are_acquire',SCRIPT)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.base=Path(self.tmp.name)
        self.src=self.base/'source'; self.src.mkdir()
        self.payload=self.base/'payload'
    def tearDown(self):
        self.tmp.cleanup()
    def test_hash_manifest_and_payload(self):
        f=self.src/'plain.txt'; f.write_bytes(b'hello')
        rows,errors,count,total=mod.scan_sources([{'source_id':'S1','path':str(self.src)}],self.payload)
        self.assertEqual((count,total),(1,5))
        self.assertFalse(errors)
        row=rows[0]
        self.assertEqual(row['sha256'],mod.sha(b'hello'))
        self.assertEqual((self.payload/Path(row['evidence_file']).name).read_bytes(),b'hello')
    def test_skips_sensitive_names_and_heuristic_content(self):
        (self.src/'.env').write_text('SAFE?')
        (self.src/'notes.txt').write_text('password = "abcdefghijk"')
        rows,errors,count,total=mod.scan_sources([{'source_id':'S1','path':str(self.src)}],self.payload)
        self.assertEqual(count,0)
        self.assertEqual(len(rows),2)
        self.assertTrue(all(r['status']=='SKIPPED_SECRET_HEURISTIC' for r in rows))
    def test_symlink_not_acquired_or_followed(self):
        outside=self.base/'outside.txt'; outside.write_text('outside')
        link=self.src/'link.txt'
        try: link.symlink_to(outside)
        except OSError: self.skipTest('symlinks unavailable')
        rows,errors,count,total=mod.scan_sources([{'source_id':'S1','path':str(self.src)}],self.payload)
        self.assertEqual(count,0)
        self.assertEqual(rows,[])
    def test_global_file_cap_stops_scan(self):
        (self.src/'a.txt').write_text('a')
        (self.src/'b.txt').write_text('b')
        second=self.base/'second'; second.mkdir(); (second/'c.txt').write_text('c')
        prior=mod.MAX_FILES
        try:
            mod.MAX_FILES=1
            rows,errors,count,total=mod.scan_sources([{'source_id':'S1','path':str(self.src)},{'source_id':'S2','path':str(second)}],self.payload)
        finally: mod.MAX_FILES=prior
        self.assertEqual(count,1)
        self.assertEqual(sum(e['error']=='LIMIT_REACHED' for e in errors),1)
        self.assertNotIn('S2',[r.get('source_id') for r in rows])
    def test_per_file_cap(self):
        (self.src/'large.txt').write_bytes(b'x'*(mod.MAX_FILE+1))
        rows,errors,count,total=mod.scan_sources([{'source_id':'S1','path':str(self.src)}],self.payload)
        self.assertEqual(count,0)
        self.assertEqual(rows[0]['status'],'SKIPPED_SIZE')
if __name__=='__main__':
    unittest.main()
