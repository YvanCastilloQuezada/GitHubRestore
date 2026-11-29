#!/usr/bin/env python3
"""ARE local read-only repository discovery/loading API."""
from __future__ import annotations
import argparse, json, os, subprocess
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

SKIP_DIRS={".git","node_modules",".venv","venv","__pycache__",".cache","dist","build"}
MAX_BODY=1024*1024

def git(path,*args,timeout=20):
    p=subprocess.run(["git","-C",str(path),*args],capture_output=True,text=True,timeout=timeout)
    if p.returncode: raise RuntimeError((p.stderr or p.stdout).strip() or "git command failed")
    return p.stdout.strip()

def repo_root(path):
    try: return Path(git(path,"rev-parse","--show-toplevel",timeout=5)).resolve()
    except Exception: return None

def safe_remote(url):
    try:
        if "://" not in url: return url.split("?")[0]
        from urllib.parse import urlsplit,urlunsplit
        u=urlsplit(url); host=u.hostname or ""
        if u.port: host += ":"+str(u.port)
        return urlunsplit((u.scheme,host,u.path,"",""))
    except Exception: return "[redacted]"

def discover(roots,max_depth=5,max_repos=500):
    found={}
    for raw in roots:
        root=Path(raw).expanduser()
        if not root.exists(): continue
        root=root.resolve()
        if repo_root(root):
            r=repo_root(root); found[str(r)]=r; continue
        for cur,dirs,files in os.walk(root,followlinks=False):
            p=Path(cur); depth=len(p.relative_to(root).parts)
            marker=".git" in dirs or ".git" in files
            dirs[:]=[d for d in dirs if d not in SKIP_DIRS and depth<max_depth and not (p/d).is_symlink()]
            if marker:
                r=repo_root(p)
                if r: found[str(r)]=r
                dirs[:]=[]
            if len(found)>=max_repos: break
    out=[]
    for r in sorted(found.values(),key=lambda x:str(x).lower()):
        try:
            refs=git(r,"for-each-ref","--format=%(refname)%00%(objectname)%00%(objecttype)").splitlines()
            out.append({"name":r.name,"path":str(r),"branch":git(r,"branch","--show-current") or "(detached HEAD)","head":git(r,"rev-parse","HEAD"),"refs_count":sum(1 for x in refs if "\\x00" in x),"status":"discovered"})
        except Exception as e: out.append({"name":r.name,"path":str(r),"status":"error","error":str(e)})
    return out

def load_repo(path):
    r=repo_root(path)
    if not r: raise ValueError("Selected path is not a Git repository.")
    refs_raw=git(r,"for-each-ref","--format=%(refname)%00%(objectname)%00%(objecttype)%00%(subject)","refs/heads","refs/remotes","refs/tags")
    refs=[]
    for line in refs_raw.splitlines():
        f=line.split("\\x00",3)
        if len(f)>=3: refs.append({"name":f[0],"sha":f[1],"type":f[2],"subject":f[3] if len(f)>3 else ""})
    branches_raw=git(r,"for-each-ref","--format=%(refname:short)%00%(objectname)%00%(subject)","refs/heads")
    branches=[]
    for line in branches_raw.splitlines():
        f=line.split("\\x00",2)
        if len(f)>=2: branches.append({"name":f[0],"sha":f[1],"subject":f[2] if len(f)>2 else ""})
    tags=git(r,"tag","--list").splitlines()
    log=git(r,"log","--all","--date=iso-strict","--format=%H%x00%P%x00%aI%x00%an%x00%s","-n","100").splitlines()
    commits=[]
    for line in log:
        f=line.split("\\x00",4)
        if len(f)>=5: commits.append({"sha":f[0],"parents":f[1].split(),"date":f[2],"author":f[3],"subject":f[4]})
    remotes=[]; seen=set()
    for line in git(r,"remote","-v").splitlines():
        f=line.split()
        if len(f)>=2 and f[0] not in seen: seen.add(f[0]); remotes.append({"name":f[0],"url":safe_remote(f[1])})
    return {"loaded":True,"name":r.name,"path":str(r),"branch":git(r,"branch","--show-current") or "(detached HEAD)","head":git(r,"rev-parse","HEAD"),"refs":refs,"refs_count":len(refs),"branches":branches,"branch_count":len(branches),"tags":tags,"tag_count":len(tags),"commit_counts":{"all":int(git(r,"rev-list","--all","--count",timeout=60)),"current":int(git(r,"rev-list","HEAD","--count",timeout=60))},"recent_commits":commits,"recent_commits_limit":100,"history_is_exhaustive":False,"remotes":remotes,"remote_freshness":"local refs only","mode":"READ_ONLY"}

class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        u=urlparse(self.path)
        if u.path=="/api/health": return self.json_response({"status":"ok","mode":"READ_ONLY"})
        if u.path=="/api/discover":
            roots=parse_qs(u.query).get("root",[]) or self.server.roots
            return self.json_response({"repositories":discover(roots,self.server.max_depth),"roots":roots})
        return super().do_GET()
    def do_POST(self):
        u=urlparse(self.path); size=int(self.headers.get("Content-Length","0"))
        if size<1 or size>MAX_BODY: return self.json_response({"error":"Request size invalid"},400)
        try: data=json.loads(self.rfile.read(size))
        except Exception: return self.json_response({"error":"Malformed JSON"},400)
        if u.path=="/api/load":
            try:
                path=str(Path(data.get("path","")).expanduser().resolve())
                discovered={x["path"] for x in discover(self.server.roots,self.server.max_depth)}
                if path not in discovered: return self.json_response({"error":"Repository must be discovered under configured roots first."},403)
                return self.json_response(load_repo(path))
            except Exception as e: return self.json_response({"error":str(e)},400)
        return self.json_response({"error":"Not found"},404)
    def json_response(self,obj,status=200):
        raw=json.dumps(obj,ensure_ascii=False).encode("utf-8")
        self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw)

def main():
    ap=argparse.ArgumentParser(description="ARE local READ-ONLY discovery and load service")
    ap.add_argument("--roots",nargs="+",required=True,help="Directories to scan for Git repositories")
    ap.add_argument("--max-depth",type=int,default=5)
    ap.add_argument("--host",default="127.0.0.1")
    ap.add_argument("--port",type=int,default=8765)
    ap.add_argument("--ui",default="are/ui/v4",help="UI directory to serve")
    a=ap.parse_args(); ui=Path(a.ui).expanduser().resolve()
    if not ui.is_dir(): ap.error(f"UI directory not found: {ui}")
    Handler.directory=str(ui); server=ThreadingHTTPServer((a.host,a.port),Handler)
    server.roots=[str(Path(x).expanduser().resolve()) for x in a.roots]; server.max_depth=max(0,a.max_depth)
    print(f"ARE local service: http://{a.host}:{a.port} | READ ONLY | {len(server.roots)} root(s)")
    server.serve_forever()

if __name__=="__main__": main()
