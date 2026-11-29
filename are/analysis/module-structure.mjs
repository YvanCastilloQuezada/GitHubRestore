/**
 * ARE F1.11 — Structural module inference and dependency graph.
 * Evidence-backed roots are manifest files. Directory grouping is heuristic.
 * No module is promoted as a canonical winner.
 */
const MARKERS = new Set(['package.json','pyproject.toml','Cargo.toml','go.mod','CMakeLists.txt','pom.xml','build.gradle','composer.json']);
export function normalizeModulePath(p='') {
  return String(p).replace(/\\/g,'/').replace(/^\.\//,'').replace(/\/+$/,'');
}
export function inferModuleRoots(records=[]) {
  const bySource=new Map();
  for(const r of records){const source=r.source_id||'UNKNOWN';const p=normalizeModulePath(r.path||'');if(!p)continue;
    if(MARKERS.has(p.split('/').pop())){const root=p.includes('/')?p.slice(0,p.lastIndexOf('/')):'';if(!bySource.has(source))bySource.set(source,[]);bySource.get(source).push({root,marker:p.split('/').pop(),evidence:'MANIFEST'});}
  }
  return bySource;
}
export function assignModules(records=[]) {
  const roots=inferModuleRoots(records), out=[];
  for(const r of records){const source=r.source_id||'UNKNOWN',p=normalizeModulePath(r.path||'');if(!p)continue;
    const sourceRoots=roots.get(source)||[];
    const matches=sourceRoots.filter(x=>x.root===''||p===x.root||p.startsWith(x.root+'/')).sort((a,b)=>b.root.length-a.root.length);
    const chosen=matches[0];let root=chosen?.root;
    if(root===undefined){const parts=p.split('/');root=parts.length>1?parts.slice(0,Math.min(2,parts.length-1)).join('/'):'[ROOT]';}
    out.push({...r,module_root:root,module_id:source+'::'+root,module_evidence:chosen?'MANIFEST':'HEURISTIC',module_marker:chosen?.marker||''});
  }
  return out;
}
export function extractImportTargets(text='') {
  const targets=new Set();
  const patterns=[
    /(?:from\s+|import\s+)(['"])([^'"]+)\1/g,
    /require\(\s*(['"])([^'"]+)\1\s*\)/g
  ];
  for(const re of patterns){let m;while((m=re.exec(String(text)))!==null){const target=m[2];if(target.startsWith('.')||target.startsWith('/')||target.startsWith('@')||!target.includes(':'))targets.add(target);}}
  return [...targets].sort();
}
export function buildDependencyGraph(modules=[], sourceTexts={}) {
  const ids=new Set(modules.map(m=>m.module_id)), edges=[], unresolved=[];
  for(const m of modules){const text=sourceTexts[m.path];if(typeof text!=='string')continue;
    for(const target of extractImportTargets(text)){
      const matches=[...ids].filter(id=>id.endsWith('::'+target)||id.endsWith('::'+target.replace(/^\.\//,'')));
      if(matches.length===1)edges.push({from:m.module_id,to:matches[0],target,confidence:'HEURISTIC'});
      else unresolved.push({from:m.module_id,target,reason:matches.length?'AMBIGUOUS':'UNRESOLVED'});
    }
  }
  const adj=new Map();for(const id of ids)adj.set(id,[]);for(const e of edges)adj.get(e.from)?.push(e.to);
  const cycles=[],seen=new Set(),stack=new Set();
  function dfs(id,path){if(stack.has(id)){cycles.push(path.slice(path.indexOf(id)).concat(id));return;}if(seen.has(id))return;seen.add(id);stack.add(id);for(const n of adj.get(id)||[])dfs(n,path.concat(n));stack.delete(id);}
  for(const id of ids)dfs(id,[id]);
  return {edges,unresolved,cycles};
}
