#!/usr/bin/env python3
"""ARE F1.13 — Audit an acquired bundle without extracting files to disk."""
import argparse, collections, hashlib, json, tarfile
from pathlib import PurePosixPath

def safe_member(name):
    p=PurePosixPath(name)
    return not p.is_absolute() and '..' not in p.parts

def audit_bundle(bundle_path):
    with tarfile.open(bundle_path,'r:gz') as tar:
        members={m.name:m for m in tar.getmembers() if m.isfile() and safe_member(m.name)}
        manifest_members=[n for n in members if n.endswith('/manifest.json') or n=='manifest.json']
        if len(manifest_members)!=1: raise ValueError('Bundle must contain exactly one safe manifest.json')
        manifest_name=manifest_members[0]
        manifest=json.load(tar.extractfile(members[manifest_name]))
        prefix=manifest_name.rsplit('/',1)[0] if '/' in manifest_name else ''
        records=manifest.get('records',[])
        acquired=[r for r in records if r.get('status')=='ACQUIRED']
        verified=[]; missing=[]; mismatches=[]
        hashes=collections.defaultdict(list); paths=collections.defaultdict(list); ext=collections.Counter(); roots=collections.Counter()
        for r in acquired:
            ef=r.get('evidence_file','')
            full=(prefix+'/'+ef if prefix else ef)
            if not safe_member(ef) or full not in members:
                missing.append({'source_id':r.get('source_id'),'path':r.get('path'),'evidence_file':ef})
                continue
            f=tar.extractfile(members[full])
            if f is None:
                missing.append({'source_id':r.get('source_id'),'path':r.get('path'),'evidence_file':ef});continue
            data=f.read()
            digest=hashlib.sha256(data).hexdigest()
            if digest!=r.get('sha256'):
                mismatches.append({'source_id':r.get('source_id'),'path':r.get('path'),'expected':r.get('sha256'),'actual':digest});continue
            row={'source_id':r.get('source_id'),'path':r.get('path'),'sha256':digest,'bytes':len(data)}
            verified.append(row); hashes[digest].append(row); paths[r.get('path','')].append(row)
            p=PurePosixPath(r.get('path',''))
            ext[p.suffix.lower() or '[no extension]']+=1
            parts=p.parts
            if len(parts)>=2: roots['/'.join(parts[:2])]+=1
            elif parts: roots[parts[0]]+=1
        shared=[{'sha256':h,'files':items} for h,items in hashes.items() if len({x['source_id'] for x in items})>1]
        divergence=[{'path':p,'items':items} for p,items in paths.items() if len({x['sha256'] for x in items})>1 and len({x['source_id'] for x in items})>1]
        return {'schema':'ARE-F1.13','bundle':str(bundle_path),'manifest_source':manifest_name,
          'counts':{'manifest_records':len(records),'acquired_manifest_records':len(acquired),'verified_files':len(verified),'missing_payload':len(missing),'hash_mismatches':len(mismatches),'shared_hash_groups':len(shared),'cross_source_path_divergences':len(divergence)},
          'verified':verified,'missing_payload':missing,'hash_mismatches':mismatches,'shared_hash_groups':shared,'cross_source_path_divergences':divergence,
          'extension_counts':dict(ext.most_common()),'top_path_roots':dict(roots.most_common(100))}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('bundle',help='F1.12 .tar.gz evidence bundle')
    ap.add_argument('--out',help='Optional JSON report path')
    args=ap.parse_args()
    report=audit_bundle(args.bundle)
    encoded=json.dumps(report,indent=2,ensure_ascii=False)
    if args.out: open(args.out,'w',encoding='utf-8').write(encoded+'\\n')
    print(encoded)
if __name__=='__main__': main()
