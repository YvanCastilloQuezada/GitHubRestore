#!/usr/bin/env python3
"""ARE local repository discovery/load API. Read-only; never fetches or mutates repositories."""
from __future__ import annotations
import argparse,json,os,subprocess
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from urllib.parse import urlparse,parse_qs,urlsplit,urlunsplit

SKIP={'.git','node_modules','.venv','venv','__pycache__','.cache','dist','build'}
MAX_BODY=1024*1024
MAX_REPOS=500
MAX_COMMITS=20000

def git(repo,*args,timeout=60):
 p=subprocess.run(['git','-C',str(repo),*args],capture_output=True,text=True,timeout=timeout)
 if p.returncode: raise RuntimeError((p.stderr or p.stdout).strip() or 'Git command failed')
 return p.stdout

def repo_root(path):
 try:return Path(git(path,'rev-parse','--show-toplevel',timeout=5).strip()).resolve()
 except Exception:return None

def redact(url):
 if '://' in url:
  u=urlsplit(url); host=u.hostname or ''
  if u.port:host+=':'+str(u.port)
  return urlunsplit((u.scheme,host,u.path,'',''))
 if '@' in url and ':' in url:
  userhost,path=url.split(':',1); return userhost.split('@',1)[-1]+':'+path
 return url

def discover(roots,max_depth=5,max_repos=MAX_REPOS):
 found={}
 for raw in roots:
  base=Path(raw).expanduser()
  if not base.exists():continue
  base=base.resolve(); direct=repo_root(base)
  if direct:found[str(direct)]=direct;continue
  for cur,dirs,files in os.walk(base,followlinks=False):
   p=Path(cur)
   try:depth=len(p.relative_to(base).parts)
   except ValueError:continue
   marker='.git' in dirs or '.git' in files
   dirs[:]=[d for d in dirs if d not in SKIP and depth<max_depth and not (p/d).is_symlink()
   if marker:
    r=repo_root(p)
    if r and r.is_relative_to(base):found[str(r)]=r
    dirs[:]=[]
   if len(found)>=max_repos:break
 result=[]
 for path_text in sorted(found,key=str.casefold):
  path=Path(path_text)
  try:
   refs=git(path,'for-each-ref','--format=%(refname)%09%(objectname)%09%(objecttype)').splitlines()
   result.append({'name':path.name,'path':str(path),'branch':git(path,'branch','--show-current').strip() or '(detached HEAD)','head':git(path,'rev-parse','HEAD').strip(),'refs_count':len(refs),'status':'discovered'})
  except Exception as e:result.append({'name':path.name,'path':str(path),'status':'error','error':str(e)})
 return result

def load_repo(path,roots,max_depth=5):
 p=Path(path).expanduser().resolve()
 if str(p) not in {r['path'] for r in discover(roots,max_depth)}:raise PermissionError('Repository must be discovered under configured roots first.')
 root=repo_root(p)
 if not root:raise ValueError('Selected path is not a Git repository.')
 refs=[]
 for line in git(root,'for-each-ref','--format=%(refname)%09%(objectname)%09%(objecttype)%09%(subject)').splitlines():
  f=line.split('\t',3)
  if len(f)>=3:refs.append({'name':f[0],'sha':f[1],'type':f[2],'subject':f[3] if len(f)>3 else ''})
 branches=[r for r in refs if r['name'].startswith('refs/heads/')]
 tags=[r for r in refs if r['name'].startswith('refs/tags/')]
 raw=git(root,'log','--all','--date=iso-strict','--format=%H%x00%P%x00%aI%x00%an%x00%s','-n',str(MAX_COMMITS)
 commits=[]
 for line in raw.splitlines():
  f=line.split('\x00',4)
  if len(f)>=5:commits.append({'sha':f[0],'parents':f[1].split(),'date':f[2],'author':f[3],'subject':f[4]})
 total=int(git(root,'rev-list','--all','--count'))
 remotes=[{'name':n,'url':redact(git(root,'remote','get-url',n).strip())} for n in git(root,'remote').splitlines()]
 return {'loaded':True,'name':root.name,'path':str(root),'branch':git(root,'branch','--show-current').strip() or '(detached HEAD)','head':git(root,'rev-parse','HEAD').strip(),'refs':refs,'refs_count':len(refs),'branches':branches,'branch_count':len(branches),'tags':tags,'tag_count':len(tags),'commit_count_total':total,'commits':commits,'commits_limit':MAX_COMMITS,'history_is_exhaustive':total<=MAX_COMMITS,'remotes':remotes,'mode':'READ_ONLY'}

class Handler(SimpleHTTPRequestHandler):
 def do_GET(self):
  u=urlparse(self.path)
  if u.path=='/api/health':return self.respond({'status':'ok','mode':'READ_ONLY'})
  if u.path=='/api/discover':
   roots=parse_qs(u.query).get('root',[]) or self.server.roots
   return self.respond({'repositories':discover(roots,self.server.max_depth),'roots':roots})
  return super().do_GET()
 def do_POST(self):
  if urlparse(self.path).path!='/api/load':return self.respond({'error':'Not found'},404)
  size=int(self.headers.get('Content-Length','0'))
  if size<1 or size>MAX_BODY:return self.respond({'error':'Request size invalid'},400)
  try:data=json.loads(self.rfile.read(size))
  except Exception:return self.respond({'error':'Malformed JSON'},400)
  try:return self.respond(load_repo(data.get('path',''),self.server.roots,self.server.max_depth))
  except PermissionError as e:return self.respond({'error':str(e)},403)
  except Exception as e:return self.respond({'error':str(e)},400)
 def respond(self,obj,status=200):
  raw=json.dumps(obj,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(raw)

def main():
 ap=argparse.ArgumentParser(description='ARE local read-only repository discovery/load API')
 ap.add_argument('--roots',nargs='+',required=True);ap.add_argument('--max-depth',type=int,default=5);ap.add_argument('--host',default='127.0.0.1');ap.add_argument('--port',type=int,default=8765);ap.add_argument('--ui',default='are/ui/v4')
 a=ap.parse_args();ui=Path(a.ui).expanduser().resolve()
 if not ui.is_dir():ap.error(f'UI directory missing: {ui}')
 Handler.directory=str(ui);srv=ThreadingHTTPServer((a.host,a.port),Handler);srv.roots=[str(Path(x).expanduser().resolve()) for x in a.roots];srv.max_depth=max(0,a.max_depth)
 print(f'ARE local API: http://{a.host}:{a.port} | READ_ONLY | roots={len(srv.roots)}');srv.serve_forever()
if __name__=='__main__':main()
