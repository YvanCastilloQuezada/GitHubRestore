#!/usr/bin/env python3
"""Synthetic tests for ARE F1.14; content text must not appear in reports."""
import importlib.util, hashlib, io, json, tarfile, tempfile
from pathlib import Path
SCRIPT=Path(__file__).parents[1]/'acquisition'/'are-content-themes.py'
spec=importlib.util.spec_from_file_location('are_content_themes',SCRIPT)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
with tempfile.TemporaryDirectory() as td:
 path=Path(td)/'bundle.tar.gz'; body=b'geometry kernel shape and urban planning. private sample text.'
 sha=hashlib.sha256(body).hexdigest()
 manifest={'records':[{'source_id':'SRC-X','path':'src/engine.py','status':'ACQUIRED','sha256':sha,'bytes':len(body),'evidence_file':'files/x.bin'}]}
 with tarfile.open(path,'w:gz') as tar:
  for name,data in {'bundle/manifest.json':json.dumps(manifest).encode(),'bundle/files/x.bin':body}.items():
   info=tarfile.TarInfo(name);info.size=len(data);tar.addfile(info,io.BytesIO(data))
 rows,errors=mod.scan_bundle(path)
 assert not errors,errors
 assert len(rows)==1,rows
 cats={x['category'] for x in rows[0]['matched_categories']}
 assert 'GEOMETRY_KERNEL' in cats and 'URBAN_MULTISCALE' in cats,cats
 assert 'private sample text' not in json.dumps(rows), 'Report leaks content'
 assert not mod.term_matches('main routine','ai'), 'Short keyword must not match inside a larger word'
 print('F1.14 thematic scanner tests: OK')
