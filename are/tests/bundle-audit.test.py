#!/usr/bin/env python3
"""Synthetic integrity tests for ARE F1.13. No real project bundle is read."""
import importlib.util, hashlib, json, tarfile, tempfile
from pathlib import Path
SCRIPT=Path(__file__).parents[1]/'acquisition'/'are-bundle-audit.py'
spec=importlib.util.spec_from_file_location('are_bundle_audit',SCRIPT)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

def build_tar(path, entries):
    with tarfile.open(path,'w:gz') as t:
        for name,data in entries.items():
            info=tarfile.TarInfo(name);info.size=len(data);t.addfile(info, __import__('io').BytesIO(data))

with tempfile.TemporaryDirectory() as td:
    base=Path(td); tarpath=base/'fixture.tar.gz'
    good=b'content-a'; bad=b'content-b'
    manifest={'records':[
      {'source_id':'S1','path':'src/a.py','status':'ACQUIRED','sha256':hashlib.sha256(good).hexdigest(),'evidence_file':'files/a.bin'},
      {'source_id':'S2','path':'src/a.py','status':'ACQUIRED','sha256':hashlib.sha256(b'expected').hexdigest(),'evidence_file':'files/b.bin'},
      {'source_id':'S3','path':'src/missing.py','status':'ACQUIRED','sha256':'0'*64,'evidence_file':'files/missing.bin'}]}
    build_tar(tarpath,{'bundle/manifest.json':json.dumps(manifest).encode(),'bundle/files/a.bin':good,'bundle/files/b.bin':bad})
    report=mod.audit_bundle(tarpath)
    assert report['counts']['verified_files']==1,report
    assert report['counts']['hash_mismatches']==1,report
    assert report['counts']['missing_payload']==1,report
    assert not mod.safe_member('../escape')
    assert not mod.safe_member('/absolute')
print('F1.13 bundle audit tests: OK')
