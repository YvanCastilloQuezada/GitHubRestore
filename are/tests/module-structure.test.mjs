import assert from 'node:assert/strict';
import {assignModules,inferModuleRoots,extractImportTargets,buildDependencyGraph} from '../analysis/module-structure.mjs';
const rec=[
 {source_id:'SRC-A',path:'repo/package.json',blob_sha:'a'.repeat(40)},
 {source_id:'SRC-A',path:'repo/src/main.js',blob_sha:'b'.repeat(40)},
 {source_id:'SRC-A',path:'repo/src/util.js',blob_sha:'c'.repeat(40)},
 {source_id:'SRC-B',path:'lib/python/pyproject.toml',blob_sha:'d'.repeat(40)},
 {source_id:'SRC-B',path:'lib/python/pkg/app.py',blob_sha:'e'.repeat(40)},
 {source_id:'SRC-C',path:'loose/readme.md',blob_sha:'f'.repeat(40)}
];
const roots=inferModuleRoots(rec);
assert.equal(roots.get('SRC-A')[0].root,'repo');
const assigned=assignModules(rec);
assert.equal(assigned.find(x=>x.path==='repo/src/main.js').module_evidence,'MANIFEST');
assert.equal(assigned.find(x=>x.path==='loose/readme.md').module_evidence,'HEURISTIC');
assert.equal(assigned.find(x=>x.path==='lib/python/pkg/app.py').module_root,'lib/python');
assert.deepEqual(extractImportTargets("import './util.js'; from ./pkg import thing; require('pkg-a')").sort(),['./util.js','./pkg','pkg-a']);
const mods=assigned.filter(x=>x.source_id==='SRC-A');
const graph=buildDependencyGraph(mods,{'repo/src/main.js':"import './util.js';",'repo/src/util.js':''});
assert.equal(graph.edges.length,0,'intra-module imports are not module dependency edges');
assert.equal(graph.cycles.length,0,'intra-module imports must not create module cycles');
assert.equal(graph.unresolved.length,0,'resolved intra-module imports are not unresolved');
console.log('F1.11 module structure tests: OK');
