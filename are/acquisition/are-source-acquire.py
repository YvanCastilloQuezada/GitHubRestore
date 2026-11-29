#!/usr/bin/env python3
"""
ARE F1.12 — Safe source-content acquisition.
Read-only on source roots. Creates a hashed evidence bundle.
Usage: python3 are-source-acquire.py --roots roots.json --out ./ARE-CONTENT-BUNDLE
"""
import argparse, csv, hashlib, json, os, re, sys, tarfile, time
from pathlib import Path

SKIP_DIRS={'.git','node_modules','.venv','venv','__pycache__','.next','dist','build','.cache'}
SKIP_NAMES={'id_rsa','id_ed25519','authorized_keys','.env','.env.local','.env.production','.npmrc','.pypirc'}
SECRET_PATTERNS=[re.compile(r'(?i)(api[_-]?key|secret|token|password|passwd|private[_-]?key)\s*[:=]\s*[^\s]{8,}'),
                  re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----')]
MAX_FILE=2*1024*1024
MAX_TOTAL=300*1024*1024
MAX_FILES=25000

def sha(b): return hashlib.sha256(b).hexdigest()
def is_secret(path, data):
    name=path.name.lower()
    if name in SKIP_NAMES or name.startswith('.env'): return True
    sample=data[:500000].decode('utf-8','ignore')
    return any(p.search(sample) for p in SECRET_PATTERNS)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--roots',required=True,help='JSON file: [{"source_id":"SRC-01","path":"/absolute/root"}]')
    ap.add_argument('--out',required=True)
    args=ap.parse_args()
    roots=json.loads(Path(args.roots).read_text(encoding='utf-8'))
    out=Path(args.out).resolve(); out.mkdir(parents=True,exist_ok=False)
    payload=out/'files'; payload.mkdir()
    rows=[]; errors=[]; total=0; count=0; stop_scan=False
    for source in roots:
        if stop_scan: break
        sid=source.get('source_id'); root=Path(source.get('path','')).expanduser().resolve()
        if not sid or not root.is_dir():
            errors.append({'source_id':sid,'root':str(root),'error':'MISSING_ROOT'}); continue
        for current,dirs,files in os.walk(root,followlinks=False):
            currentp=Path(current)
            dirs[:]=sorted(d for d in dirs if d not in SKIP_DIRS and not (currentp/d).is_symlink())
            for name in sorted(files):
                if stop_scan: break
                p=currentp/name
                try:
                    if p.is_symlink() or not p.is_file(): continue
                    rel=p.relative_to(root).as_posix()
                    size=p.stat().st_size
                    if size>MAX_FILE: rows.append({'source_id':sid,'path':rel,'status':'SKIPPED_SIZE','bytes':size}); continue
                    if count>=MAX_FILES or total+size>MAX_TOTAL:
                        errors.append({'source_id':sid,'path':rel,'error':'LIMIT_REACHED'})
                        stop_scan=True
                        break
                    b=p.read_bytes()
                    if is_secret(p,b):
                        rows.append({'source_id':sid,'path':rel,'status':'SKIPPED_SECRET_HEURISTIC','bytes':len(b)}); continue
                    digest=sha(b); key=hashlib.sha256((sid+'\0'+rel).encode()).hexdigest()
                    target=payload/(key+'.bin'); target.write_bytes(b)
                    rows.append({'source_id':sid,'path':rel,'status':'ACQUIRED','bytes':len(b),'sha256':digest,'evidence_file':'files/'+target.name})
                    count+=1; total+=len(b)
                except Exception as e: errors.append({'source_id':sid,'path':str(p),'error':type(e).__name__+': '+str(e)})
    manifest={'schema':'ARE-F1.12','generated_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'files_acquired':count,'bytes_acquired':total,'records':rows,'errors':errors,
              'policy':{'read_only':True,'symlinks_followed':False,'max_file_bytes':MAX_FILE,'max_total_bytes':MAX_TOTAL,'max_files':MAX_FILES,'secret_filter':'heuristic; not a guarantee'}}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
    (out/'manifest.sha256').write_text(sha((out/'manifest.json').read_bytes())+'  manifest.json\n',encoding='utf-8')
    archive=out.with_suffix('.tar.gz')
    with tarfile.open(archive,'w:gz') as tar: tar.add(out,arcname=out.name)
    print(json.dumps({'bundle':str(archive),'manifest':str(out/'manifest.json'),'acquired':count,'bytes':total,'errors':len(errors)},indent=2))
if __name__=='__main__': main()
