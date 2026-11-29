#!/usr/bin/env python3
"""ARE F1.14 — Content-aware thematic candidate index; no source text is exported."""
import argparse, csv, hashlib, json, re, tarfile
from pathlib import PurePosixPath

THEMES={
 'GEOMETRY_KERNEL':['geometry','geometric','kernel','occt','opencascade','manifold','mesh','solid','brep','topology','shape'],
 'ARCHITECTURE_DESIGN':['architecture','architectural','design','building','facade','floorplan','space','typology'],
 'AI_COPILOT_GENERATION':['copilot','assistant','agent','llm','prompt','generative','generation','ai'],
 'BIM_DIGITAL_TWIN':['bim','ifc','digital twin','revit','building information','model coordination'],
 'URBAN_MULTISCALE':['urban','city','district','neighborhood','territory','regional','planning','landscape'],
 'ENERGY_SIMULATION':['energy','simulation','thermal','hvac','epw','idf','eplus','daylight'],
 'ENGINES_INTEGRATIONS':['engine','integration','adapter','connector','plugin','provider','api'],
 'WEBAR_GEO_VISUALIZATION':['webar','ar.js','webxr','geospatial','leaflet','mapbox','three.js','visualization'],
 'STANDARDS_EVIDENCE':['standard','normative','evidence','audit','validation','test','compliance','traceability'],
 'ARE_RECOVERY_GIT':['git','recovery','restore','clone','branch','commit','repository','consolidation']
}
EXTENSIONS={'.py':'python','.js':'javascript','.mjs':'javascript','.ts':'typescript','.tsx':'typescript','.jsx':'javascript','.json':'json','.md':'markdown','.yml':'yaml','.yaml':'yaml','.sh':'shell','.sql':'sql','.css':'css','.html':'html','.rs':'rust','.go':'go','.java':'java','.cpp':'cpp','.c':'c','.h':'c/cpp','.toml':'toml'}

def safe_member(name):
 p=PurePosixPath(name)
 return not p.is_absolute() and '..' not in p.parts

def term_matches(text, term):
 # Avoid short tokens matching inside unrelated words (e.g. 'ai' in 'main').
 pattern=r'(?<![a-z0-9])'+re.escape(term)+r'(?![a-z0-9])'
 return re.search(pattern,text,re.IGNORECASE) is not None

def scan_bundle(bundle_path):
 rows=[]; errors=[]
 with tarfile.open(bundle_path,'r:gz') as tar:
  members={m.name:m for m in tar.getmembers() if m.isfile() and safe_member(m.name)}
  manifests=[n for n in members if n.endswith('/manifest.json') or n=='manifest.json']
  if len(manifests)!=1: raise ValueError('Exactly one safe manifest required')
  mn=manifests[0]; manifest=json.load(tar.extractfile(members[mn]))
  prefix=mn.rsplit('/',1)[0] if '/' in mn else ''
  for rec in manifest.get('records',[]):
   if rec.get('status')!='ACQUIRED': continue
   evidence=rec.get('evidence_file','')
   if not safe_member(evidence): errors.append({'path':rec.get('path'),'reason':'UNSAFE_PAYLOAD_PATH'});continue
   full=(prefix+'/'+evidence if prefix else evidence)
   member=members.get(full)
   if not member: errors.append({'path':rec.get('path'),'reason':'MISSING_PAYLOAD'});continue
   data=tar.extractfile(member).read()
   if hashlib.sha256(data).hexdigest()!=rec.get('sha256'):errors.append({'path':rec.get('path'),'reason':'SHA_MISMATCH'});continue
   # Content classification only; matched line bodies are never emitted.
   text=data[:2*1024*1024].decode('utf-8','ignore')
   low=text.lower(); matches=[]
   for category,terms in THEMES.items():
    found=sorted(set(term for term in terms if term_matches(low,term)))
    if found: matches.append({'category':category,'terms':found,'score':len(found)})
   if not matches: continue
   matches.sort(key=lambda x:(-x['score'],x['category']))
   path=rec.get('path',''); ext=PurePosixPath(path).suffix.lower()
   rows.append({'source_id':rec.get('source_id'),'path':path,'sha256':rec.get('sha256'),'bytes':rec.get('bytes',len(data)),'language':EXTENSIONS.get(ext,'unknown'),'matched_categories':matches,'match_count':sum(m['score'] for m in matches)})
 return rows,errors

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('bundle');ap.add_argument('--json-out');ap.add_argument('--csv-out');args=ap.parse_args()
 rows,errors=scan_bundle(args.bundle)
 result={'schema':'ARE-F1.14','candidate_files':len(rows),'integrity_errors':len(errors),'candidates':rows,'errors':errors}
 encoded=json.dumps(result,indent=2,ensure_ascii=False)
 print(encoded)
 if args.json_out:open(args.json_out,'w',encoding='utf-8').write(encoded+'\\n')
 if args.csv_out:
  with open(args.csv_out,'w',encoding='utf-8',newline='') as f:
   writer=csv.DictWriter(f,fieldnames=['source_id','path','sha256','bytes','language','match_count','matched_categories']);writer.writeheader()
   for row in rows:writer.writerow({**row,'matched_categories':json.dumps(row['matched_categories'],ensure_ascii=False)})
if __name__=='__main__':main()
