/* ARE V4 UI shell. All records below are DEMO UI data, not real repository evidence. */
const colors=['#20e887','#bc70ff','#1688ff','#ffbd27','#ff54a8','#00d8ff'];
let repos=[
 {name:'sicl-core-arki-authority',path:'/home/arki/ARKI/canonical/sicl-core',branch:'main',refs:130,worktrees:6,changes:3,status:'ok'},
 {name:'sicl-core-copilot-cp00-06',path:'/home/arki/ARKI/worktrees/sicl-core-copilot-cp00-06',branch:'main',refs:130,worktrees:6,changes:31,status:'ok'},
 {name:'sicl-core-origin-baseline',path:'/home/arki/ARKI/worktrees/sicl-core-origin-baseline',branch:'main',refs:130,worktrees:6,changes:0,status:'ok'},
 {name:'sicl-core-ucg-clean-pr',path:'/home/arki/ARKI/worktrees/sicl-core-ucg-clean-pr',branch:'main',refs:130,worktrees:6,changes:0,status:'ok'},
 {name:'sicl-core-ucg-r2-clean',path:'/home/arki/ARKI/worktrees/sicl-core-ucg-r2-clean',branch:'main',refs:130,worktrees:6,changes:2,status:'ok'}];
let branches=[{name:'main',color:colors[0],head:true},{name:'release/v0.9',color:colors[1]},{name:'feature/arki-auth',color:colors[2]},{name:'fix/ucg-r2',color:colors[3]},{name:'feature/recovery',color:colors[4]},{name:'feature/dev',color:colors[5]}];
let commits=[
 {hash:'cfc3517',message:'Integración de autenticación y ajustes de inventario para ARE',author:'Yvan Castillo',age:'2 días',branch:'main',tag:'v0.2.0',state:'Verificado',stateClass:'verified',files:['src/auth/arki_auth.py','src/api/inventory.py','src/core/middleware.py','tests/test_auth.py'],added:247,removed:21,parents:'a7e91d3',children:'—',evidence:true},
 {hash:'a7e91d3',message:'Refactor(core): limpieza de middleware y validación',author:'Yvan Castillo',age:'3 días',branch:'feature/arki-auth',tag:'',state:'Analizado',stateClass:'pending',files:['src/core/middleware.py','src/config/settings.py'],added:118,removed:6,parents:'9d3f4a2',children:'cfc3517',evidence:false},
 {hash:'9d3f4a2',message:'Fix(api): manejo de errores en endpoint de repositorios',author:'Yvan Castillo',age:'4 días',branch:'feature/arki-auth',tag:'',state:'En revisión',stateClass:'review',files:['src/api/repos.py','tests/test_repos.py'],added:44,removed:9,parents:'6b2e1f0',children:'a7e91d3',evidence:false},
 {hash:'6b2e1f0',message:'Feature(recovery): API de inventario para ARE',author:'Yvan Castillo',age:'4 días',branch:'fix/ucg-r2',tag:'',state:'En revisión',stateClass:'review',files:['src/recovery/inventory.py','tests/test_inventory.py','docs/ARE-integration.md'],added:68,removed:0,parents:'3e91c48',children:'9d3f4a2',evidence:false},
 {hash:'3e91c48',message:'Merge: feature/arki-auth → main',author:'Yvan Castillo',age:'5 días',branch:'main',tag:'',state:'Analizado',stateClass:'pending',files:['src/auth/','src/core/'],added:23,removed:8,parents:'f8d7a11; 6b2e1f0',children:'6b2e1f0',evidence:false,merge:true},
 {hash:'f8d7a11',message:'Feature(arki-auth): validación de tokens',author:'Yvan Castillo',age:'5 días',branch:'feature/arki-auth',tag:'',state:'Analizado',stateClass:'pending',files:['src/auth/token.py','tests/test_tokens.py'],added:102,removed:0,parents:'e2cd09d',children:'3e91c48',evidence:false},
 {hash:'e2cd09d',message:'Docs(api): actualización OpenAPI y ejemplos',author:'Yvan Castillo',age:'6 días',branch:'main',tag:'',state:'Pendiente',stateClass:'pending',files:['docs/openapi.md','README.md'],added:14,removed:3,parents:'b6a4e7c',children:'f8d7a11',evidence:false},
 {hash:'b6a4e7c',message:'Chore(deps): actualización de dependencias',author:'Yvan Castillo',age:'6 días',branch:'main',tag:'',state:'Pendiente',stateClass:'pending',files:['package.json','pnpm-lock.yaml'],added:12,removed:4,parents:'4d8e9b0',children:'e2cd09d',evidence:false}
];
let refSnapshot=[],tagSnapshot=[],snapshotHead='',activeRepo=0,selectedCommit=0,inspectMode='detail',activeTable='commits',zoom=100,filteredBranches=new Set(branches.map(b=>b.name)),folded=new Set(),page=1,inventoryLoaded=false;
const $=id=>document.getElementById(id);
function toast(msg){let t=$('toast');t.textContent=msg;t.classList.add('show');setTimeout(()=>t.classList.remove('show'),2500)}
function esc(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function inventoryRepoToUi(r){
 const worktrees=Array.isArray(r.working_trees)?r.working_trees:[];
 const branchNames=Array.isArray(r.branches)?r.branches.map(x=>typeof x==='string'?x:(x.ref||x.name||x.branch||'')).filter(Boolean):[];
 const currentBranch=(worktrees[0]?.status?.branch)||r.default_branch||branchNames[0]||'(sin rama detectada)';
 const changes=worktrees.reduce((sum,w)=>sum+(Array.isArray(w.status?.changes)?w.status.changes.length:0),0);
 return {name:r.name||basename(r.path),path:r.path||'',branch:currentBranch,refs:Array.isArray(r.branches)?r.branches.length:0,
   worktrees:Array.isArray(r.worktrees)?r.worktrees.length:worktrees.length,changes,status:r.scan_status||'unknown',
   scan_status:r.scan_status||'unknown',branchNames,remotes:Array.isArray(r.remotes)?r.remotes:[],working_trees:worktrees,
   stashes:Array.isArray(r.stashes)?r.stashes:[],fingerprint:r.repository_fingerprint_sha256||'',errors:r.working_tree_errors||[]};
}
function basename(path){return String(path||'').split('/').filter(Boolean).pop()||'repo';}
function syncRepoSelect(){const sel=$('repoSelect');if(sel){sel.innerHTML=repos.map((r,i)=>`<option value="${i}">${esc(r.name)}</option>`).join('');sel.selectedIndex=Math.min(activeRepo,repos.length-1);}const bs=$('branchSelect');if(bs&&branches.length){bs.innerHTML=branches.map(b=>`<option value="${esc(b.name)}">${esc(b.name)}</option>`).join('');bs.value=branches.find(b=>b.head)?.name||branches[0].name;}}
function renderRepos(){
 let q=$('repoSearch').value.toLowerCase();
 let matches=repos.map((r,idx)=>({r,idx})).filter(x=>x.r.name.toLowerCase().includes(q)||x.r.path.toLowerCase().includes(q));
 $('repoList').innerHTML=matches.map(({r,idx})=>`<div class="repo-card ${idx===activeRepo?'selected':''}" data-repo="${idx}"><h3>▤ ${esc(r.name)}</h3><div class="repo-path">${esc(r.path)}</div><div class="repo-meta"><span>${esc(r.branch)} · ${r.refs} refs</span><span class="status-dot">${esc(r.status)}</span></div></div>`).join('')||'<div class="muted">No hay repositorios que coincidan.</div>';
 $('repoCount').textContent=repos.length; if($('realRefsCount'))$('realRefsCount').textContent=repos.reduce((sum,r)=>sum+(r.refs||0),0); if($('realCommitsCount'))$('realCommitsCount').textContent='No conectado';
 if(repos[activeRepo]) $('branchRepoLabel').textContent='Repositorio: '+repos[activeRepo].name;
 document.querySelectorAll('.repo-card').forEach(el=>el.addEventListener('click',()=>{activeRepo=+el.dataset.repo;renderRepos();renderBranches();renderGraph();renderTable();renderInspector()}));
}
function importInventoryFile(file){
 const reader=new FileReader();
 reader.onload=()=>{
  try{
   const data=JSON.parse(String(reader.result));
   if(!data||!Array.isArray(data.repositories))throw new Error('El JSON no contiene un arreglo repositories.');
   const mapped=data.repositories.map(inventoryRepoToUi);
   if(!mapped.length)throw new Error('El inventario no contiene repositorios.');
   repos=mapped; activeRepo=0; selectedCommit=0; inventoryLoaded=true; syncRepoSelect(); if($('tableStatus'))$('tableStatus').textContent='Inventario importado · commits pendientes de conectar en Genealogía';
   branches=deriveBranchesFromInventory(mapped[0]); filteredBranches=new Set(branches.map(b=>b.name)); syncRepoSelect();
   commits=[]; page=1;
   renderRepos();renderBranches();renderGraph();renderTable();renderInspector();

/* ARE REAL GENEALOGY SNAPSHOT IMPORT — no Git operations, client-side only. */
function renderTableReal(){
 const body=$('commitTable').querySelector('tbody'),q=$('commitSearch').value.toLowerCase();
 const reach=selectedRefReachability();
 const rows=commits.filter(c=>reach.has(c.hash)&&`${c.hash} ${c.message} ${c.author} ${c.refs.join(' ')} ${c.tags.join(' ')}`.toLowerCase().includes(q));
 const max=Number($('rowsSelect').value)||7,start=(page-1)*max,visible=rows.slice(start,start+max);
 body.innerHTML=visible.map(c=>{const idx=commits.indexOf(c);return `<tr data-commit="${idx}" class="${idx===selectedCommit?'selected':''}"><td><input type="checkbox" class="rowcheck"></td><td class="mono" title="${c.hash}">${c.hash.slice(0,10)}</td><td title="${esc(c.message)}">${esc(c.message.slice(0,60))}</td><td>${esc(c.author)}</td><td>${esc(c.date||'Fecha no disponible')}</td><td><span class="branch-tag">${esc(c.refs.join(', ')||'Sin ref asignada')}</span></td><td>${c.tags.length?esc(c.tags.join(', ')):'—'}</td><td><span class="state pending">Snapshot</span></td></tr>`}).join('');
 body.querySelectorAll('tr').forEach(tr=>tr.onclick=e=>{if(e.target.type==='checkbox')return;selectedCommit=+tr.dataset.commit;renderTableReal();renderInspectorReal();renderGraphReal({});});
 $('pageInfo').textContent=`${start+1}–${Math.min(start+visible.length,rows.length)} de ${rows.length} commits`;
}
function renderInspectorReal(){
 const c=commits[selectedCommit];if(!c){$('inspectorContent').innerHTML=card('Genealogía','Sin commit seleccionado.');return;}
 const parents=c.parents.length?c.parents.join(', '):'(raíz)'; const refs=c.refs.join(', ')||'(sin ref directa)'; const tags=c.tags.join(', ')||'(sin tag)';
 $('inspectorContent').innerHTML=card('Commit real · '+c.hash,`<p><strong>Hash:</strong> <span class="mono">${esc(c.hash)}</span></p><p><strong>Mensaje:</strong> ${esc(c.message)}</p><p><strong>Autor:</strong> ${esc(c.author)}</p><p><strong>Fecha:</strong> ${esc(c.date||'No disponible en el diagnóstico')}</p><p><strong>Padres:</strong> <span class="mono">${esc(parents)}</span></p><p><strong>Hijos en snapshot:</strong> ${commits.filter(x=>Array.isArray(x.parents)&&x.parents.includes(c.hash)).length}</p><p><strong>Refs directas:</strong> ${esc(refs)}</p><p><strong>Tags directos:</strong> ${esc(tags)}</p><p><strong>HEAD snapshot:</strong> ${esc(snapshotHead||'No identificado')}</p><p><strong>Origen:</strong> Diagnóstico Git importado, snapshot de lectura</p><p><strong>Evidencia:</strong> No calculada por ARE; solo datos capturados</p>`);
}
const originalInventoryHandler=$('inventoryBtn').onclick;
$('inventoryBtn').onclick=()=>{
 const inp=document.createElement('input');inp.type='file';inp.accept='.txt,.json,application/json,text/plain';
 inp.onchange=()=>{const f=inp.files?.[0];if(!f)return;if(f.name.toLowerCase().endsWith('.txt'))importGenealogySnapshot(f);else originalInventoryHandler();};
 inp.click();
};

   toast(`Inventario cargado: ${mapped.length} repositorios. Datos reales del archivo.`);
  }catch(err){toast('Inventario rechazado: '+(err.message||err));}
 };
 reader.onerror=()=>toast('No se pudo leer el archivo seleccionado.');
 reader.readAsText(file);
}
function deriveBranchesFromInventory(repo){
 const names=repo.branchNames?.length?repo.branchNames:[repo.branch];
 return names.map((name,i)=>({name,color:colors[i%colors.length],head:name===repo.branch}));
}
function renderBranches(){let q=$('branchSearch').value.toLowerCase();$('branchList').innerHTML=branches.filter(b=>b.name.toLowerCase().includes(q)).map(b=>`<label class="branch-item"><input type="checkbox" ${filteredBranches.has(b.name)?'checked':''} data-branch="${b.name}"><span class="branch-color" style="background:${b.color}"></span>${esc(b.name)} ${b.head?'<span class="muted">HEAD</span>':''}</label>`).join('');$('branchLegend').innerHTML=branches.filter(b=>filteredBranches.has(b.name)).map(b=>`<label class="legend-row"><input type="checkbox" checked data-branch="${b.name}"><span class="branch-color" style="background:${b.color}"></span>${esc(b.name)}</label>`).join('');document.querySelectorAll('[data-branch]').forEach(cb=>cb.addEventListener('change',()=>{if(cb.checked)filteredBranches.add(cb.dataset.branch);else filteredBranches.delete(cb.dataset.branch);renderBranches();if(inventoryLoaded&&typeof renderGraphReal==='function'){page=1;const reachable=selectedRefReachability();if(commits[selectedCommit]&&!reachable.has(commits[selectedCommit].hash)){const first=commits.findIndex(c=>reachable.has(c.hash));selectedCommit=first>=0?first:0;}renderGraphReal({});renderTableReal();renderInspectorReal();}else{renderGraph();renderTable();renderInspector();}}));}
function renderGraph(){
 const svg=$('branchGraph');
 const showCommits=$('branchGraph')&&document.querySelector('[data-event="commits"]').checked;
 const showMerges=document.querySelector('[data-event="merges"]').checked;
 const showTags=document.querySelector('[data-event="tags"]').checked;
 const active=branches.filter(b=>filteredBranches.has(b.name));
 const laneY=active.map((b,i)=>80+i*48), laneMap=new Map(active.map((b,i)=>[b.name,laneY[i]]));
 const W=900, left=65, right=850, count=Math.max(commits.length,2), step=(right-left)/(count-1);
 let markup='';
 active.forEach((b,i)=>{const y=laneY[i];markup+=`<path d="M35 ${y} H870" stroke="${b.color}" stroke-width="2" opacity=".55" fill="none"/>`;});
 if(showCommits&&commits.length){
   const pos=new Map(); commits.forEach((c,i)=>{if(laneMap.has(c.branch))pos.set(c.hash,{x:left+i*step,y:laneMap.get(c.branch),color:branches.find(b=>b.name===c.branch)?.color||'#8aa0b8'});});
   if(showMerges){commits.forEach(c=>{const child=pos.get(c.hash);if(!child)return;String(c.parents||'').split(';').map(x=>x.trim()).filter(Boolean).forEach(parentHash=>{const parent=pos.get(parentHash);if(parent)markup+=`<path d="M${parent.x} ${parent.y} C${parent.x+30} ${parent.y}, ${child.x-30} ${child.y}, ${child.x} ${child.y}" stroke="${child.color}" stroke-width="2.5" fill="none" opacity=".8"/>`;});});}
   commits.forEach((c,i)=>{const p=pos.get(c.hash);if(!p)return;const isSelected=i===selectedCommit;markup+=`<g class="gene-node" data-node-commit="${i}" tabindex="0" role="button" aria-label="Commit ${esc(c.hash)}"><circle cx="${p.x}" cy="${p.y}" r="${isSelected?11:7}" fill="#101c2c" stroke="${p.color}" stroke-width="3"/><circle cx="${p.x}" cy="${p.y}" r="${isSelected?16:0}" fill="none" stroke="${p.color}" opacity=".55"/><title>${esc(c.hash+' — '+c.message)}</title></g>`;
   if(showTags&&c.tag)markup+=`<g><rect x="${p.x-28}" y="${p.y-27}" width="56" height="18" rx="5" fill="#132e45" stroke="${p.color}"/><text x="${p.x}" y="${p.y-14}" text-anchor="middle" fill="#aaf4ff" font-size="10">${esc(c.tag)}</text></g>`;
   });
 }
 svg.innerHTML=markup;svg.style.transform=`scale(${zoom/100})`;
 svg.querySelectorAll('[data-node-commit]').forEach(node=>{const pick=()=>{selectedCommit=Number(node.dataset.nodeCommit);renderTable();renderInspector();renderGraph();};node.addEventListener('click',pick);node.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();pick();}});});
}
function getFiltered(){let q=$('commitSearch').value.toLowerCase();return commits.filter(c=>filteredBranches.has(c.branch)&&(`${c.hash} ${c.message} ${c.author} ${c.branch} ${c.tag}`.toLowerCase().includes(q)));}
function renderTable(){let body=$('commitTable').querySelector('tbody');let rows=getFiltered();if(!commits.length){body.innerHTML='';$('pageInfo').textContent='Historia de commits: pendiente del siguiente sector (Genealogía).';return;}let max=Number($('rowsSelect').value);let start=(page-1)*max;let visible=rows.slice(start,start+max);body.innerHTML=visible.map((c,i)=>`<tr data-commit="${commits.indexOf(c)}" class="${commits.indexOf(c)===selectedCommit?'selected':''}"><td><input type="checkbox" class="rowcheck"></td><td class="mono">${esc(c.hash)}</td><td title="${esc(c.message)}">${esc(c.message.slice(0,38))}${c.message.length>38?'…':''}</td><td>${esc(c.author)}</td><td>${esc(c.age)}</td><td><span class="branch-tag">${esc(c.branch)}</span></td><td>${c.tag?`<span class="tag-label">${esc(c.tag)}</span>`:'—'}</td><td><span class="state ${c.stateClass}">${esc(c.state)}</span></td></tr>`).join('');body.querySelectorAll('tr').forEach(tr=>tr.addEventListener('click',e=>{if(e.target.type==='checkbox')return;selectedCommit=+tr.dataset.commit;renderTable();renderInspector();renderGraph()}));$('pageInfo').textContent=`Mostrando ${rows.length?start+1:0}–${Math.min(start+visible.length,rows.length)} de ${rows.length} commits (datos de muestra)`;}
function card(title,body){return `<section class="inspect-card"><div class="inspect-head">${title}</div><div class="inspect-body">${body}</div></section>`}
function renderInspector(){if(!commits.length){$('inspectorContent').innerHTML=card('Repositorio seleccionado',`<p><strong>${esc(repos[activeRepo]?.name||'—')}</strong></p><p>La lectura de inventario está activa. El inspector de commits se conectará en el sector Genealogía.</p>`);return;}let c=commits[selectedCommit]||commits[0];let content='';if(inspectMode==='detail'){content+=card('⌘ '+esc(c.hash)+' · '+(c.evidence?'✓ Verificado':'○ Sin verificar'),`<p><strong>Mensaje:</strong> ${esc(c.message)}</p><p><strong>Autor:</strong> ${esc(c.author)}</p><p><strong>Fecha / antigüedad:</strong> ${esc(c.age)}</p><p><strong>Rama:</strong> <span class="branch-tag">${esc(c.branch)}</span></p><p><strong>Tag:</strong> ${c.tag?esc(c.tag):'—'}</p><p><strong>Padres:</strong> <span class="mono">${esc(c.parents)}</span></p><p><strong>Hijos:</strong> <span class="mono">${esc(c.children)}</span></p>`);content+=card('▱ Archivos modificados ('+c.files.length+')',c.files.map(f=>`<div class="file-row"><span>${esc(f)}</span><span class="muted">± —</span></div>`).join('')+`<p class="muted">Estadísticas de diff no conectadas todavía.</p>`);content+=card('⬡ Verificación de evidencia',`<div class="checkline"><span class="check">${c.evidence?'✓':'○'}</span> Integridad (hash): ${c.evidence?'Muestra ilustrativa':'No verificada'}</div><div class="checkline"><span class="check">${c.evidence?'✓':'○'}</span> Cobertura: No conectada</div><div class="checkline"><span class="check">${c.evidence?'✓':'○'}</span> Procedencia: No conectada</div><div class="checkline"><span class="check">${c.evidence?'✓':'○'}</span> Pruebas asociadas: No conectadas</div><button class="btn" data-action="evidence">Abrir evidencia</button>`);content+=card('⌘ Referencias de origen',`<p>Repositorio: <strong>${esc(repos[activeRepo].name)}</strong></p><p>Refs locales: <span class="mono">refs/heads/${esc(c.branch)}</span></p><p>Refs remotas: No consultadas</p><p>Tipo: Commit</p>`);content+=card('✎ Notas de investigación',`<textarea id="researchNotes" placeholder="Registrar observaciones, hipótesis o hallazgos..."></textarea><button class="btn" data-action="save-note">Guardar nota local UI</button>`);content+=card('⚙ Acciones de contexto',`<div class="action-row"><button class="btn" data-action="compare">Comparar</button><button class="btn" data-action="tree">Ver en árbol</button><button class="btn" data-action="export">Exportar selección</button></div>`)}else if(inspectMode==='diff'){content=card('Diferencias del commit · '+c.hash,`<p>Esta vista es UI. El diff real no está conectado.</p><pre class="mono">+ ${esc(c.files[0]||'archivo')}
- (diff real pendiente de integración)</pre>`)+card('Resumen ilustrativo',`<p>Archivos: ${c.files.length}</p><p>Adiciones: +${c.added}</p><p>Eliminaciones: -${c.removed}</p>`)}else{content=card('Evidencia del elemento seleccionado',`<p>Estado declarado en mockup: ${c.evidence?'Ejemplo verificado':'Pendiente'}</p><p>Hash real: no disponible</p><p>Inventario: no conectado</p><p>Runner de pruebas: no conectado</p><button class="btn" data-action="evidence">Abrir panel de evidencia</button>`)+card('Regla de evidencia',`<p><strong>CERO DEUDA — No Evidence = No Green.</strong></p><p>La UI no marcará elementos reales como verificados hasta conectarse a evidencia generada y validada.</p>`)}$('inspectorContent').innerHTML=content;document.querySelectorAll('[data-action]').forEach(b=>b.addEventListener('click',()=>handleAction(b.dataset.action,c)));}
function handleAction(a,c){if(a==='compare')openModal('Comparar commits',`Seleccionado: <b>${esc(c.hash)}</b><p>La selección y el flujo de comparación UI están preparados. Falta conectar la lectura Git real.</p><button class="btn primary" id="modalConfirm">Crear comparación UI</button>`);else if(a==='tree')toast('Commit seleccionado en el árbol visual. El árbol es una muestra UI.');else if(a==='export')openModal('Exportar selección',`<p>Exportación de UI de muestra:</p><textarea readonly>${esc(JSON.stringify({commit:c.hash,message:c.message,branch:c.branch,files:c.files},null,2))}</textarea><button class="btn" id="copyExport">Copiar JSON</button>`);else if(a==='evidence')setInspect('evidence');else if(a==='save-note'){let v=$('researchNotes')?.value||'';if(v.trim())toast('Nota capturada en esta sesión UI (no persistida).');else toast('Escribe una nota primero.');}}
function setInspect(m){inspectMode=m;document.querySelectorAll('.inspector-tabs button').forEach(b=>b.classList.toggle('active',b.dataset.inspect===m));renderInspector()}
function openModal(title,body){$('modalTitle').textContent=title;$('modalBody').innerHTML=body;$('modal').classList.remove('hidden');let confirm=$('modalConfirm');if(confirm)confirm.onclick=()=>toast('Panel de comparación UI: backend pendiente');let copy=$('copyExport');if(copy)copy.onclick=()=>toast('Selecciona y copia el JSON desde el cuadro.');}

/* ARE V4.11 — Thematic workspace shell. No candidate evidence is fabricated. */
const ARE_THEMES=[["GEOMETRY_KERNEL","Geometría, topología, sólidos y mallas.","geometry · kernel · AGK · shape · mesh · topology"],["ARCHITECTURE_DESIGN","Arquitectura, tipologías, edificios y espacios.","architecture · design · typology · building"],["AI_COPILOT_GENERATION","Copiloto, agentes, IA, funnel y generación.","copilot · AI · agent · prompt · funnel"],["BIM_DIGITAL_TWIN","BIM, IFC, gemelos digitales y dimensiones.","BIM · IFC · digital twin · 3D–7D"],["URBAN_MULTISCALE","Ciudad, distrito, región, paisaje y escalas.","urban · city · district · region · landscape"],["ENERGY_SIMULATION","Energía, clima, simulación y sostenibilidad.","energy · climate · simulation · thermal"],["ENGINES_INTEGRATIONS","Motores, adaptadores, plugins, integraciones y Solver.","engine · adapter · plugin · Solver"],["WEBAR_GEO_VISUALIZATION","WebAR, geolocalización, mapas y visualizadores.","WebAR · geospatial · map · viewer"],["STANDARDS_EVIDENCE","Normas, auditorías, pruebas, validación y evidencia.","standards · audit · test · evidence"],["ARE_RECOVERY_GIT","Clones, recuperación, ramas, Git e inventarios.","clone · recovery · backup · branch · manifest"]];
function renderAreThemes(query=''){
 const grid=$('areThemeGrid');if(!grid)return;const q=query.toLowerCase().trim();
 const list=ARE_THEMES.filter(([id,desc,terms])=>(id+' '+desc+' '+terms).toLowerCase().includes(q));
 grid.innerHTML=list.map(([id,desc,terms])=>`<article class="are-theme-card" data-theme="${esc(id)}"><h3>${esc(id)}</h3><p>${esc(desc)}</p><div class="are-theme-bottom"><span>Filtros: ${esc(terms)}</span><span class="are-empty">Sin extracción</span></div></article>`).join('')||'<p>No hay categorías que coincidan con el filtro.</p>';
 $('areThemeCount').textContent=list.length+' categorías visibles · 0 candidatos cargados';if(typeof renderAreThemeCounts==='function')renderAreThemeCounts();
 grid.querySelectorAll('[data-theme]').forEach(cardEl=>cardEl.onclick=()=>{grid.querySelectorAll('.are-theme-card').forEach(x=>x.classList.remove('selected'));cardEl.classList.add('selected');const [id,desc,terms]=ARE_THEMES.find(x=>x[0]===cardEl.dataset.theme);$('areThemeDetail').innerHTML='<div class="are-theme-detail-title">'+esc(id)+'</div><p>'+esc(desc)+'</p><ul><li>Estado actual: categoría definida, candidatos aún no importados.</li><li>Filtro de rutas previsto: '+esc(terms)+'</li><li>Próximo paso: extracción F1.6, inspección de contenido y revisión de procedencia.</li></ul><p><strong>No se considera evidencia ni módulo consolidado.</strong></p>';renderAreCandidateRows(id);});
}
$('areThemeSearch')?.addEventListener('input',e=>renderAreThemes(e.target.value));

/* ARE V4.11.1 — client-side F1.6 CSV intake/review. Session-only; no backend writes. */
let areCandidates=[];let areSelectedCategory='';
const ARE_CSV_FIELDS=['category','source_id','source_root','repo_type','path','matched_terms','git_status','blob_sha','source_health','review_status'];
function areParseCsvDetailed(input){
 const errors=[],rows=[];const text=String(input||'').replace(/^\uFEFF/,'');
 let row=[],field='',quoted=false,closedQuote=false,line=1,rowLine=1;
 for(let i=0;i<text.length;i++){
  const ch=text[i];
  if(quoted){
   if(ch==='"'&&text[i+1]==='"'){field+='"';i++;}
   else if(ch==='"'){quoted=false;closedQuote=true;}
   else{field+=ch;if(ch==='\n')line++;}
  }else{
   if(ch==='"'){if(field.length||closedQuote)errors.push('Línea '+line+': comilla fuera de posición.');else quoted=true;}
   else if(ch===','){row.push(field);field='';closedQuote=false;}
   else if(ch==='\n'){row.push(field);field='';if(row.some(x=>x.trim()))rows.push({cells:row,line:rowLine});row=[];closedQuote=false;line++;rowLine=line;}
   else if(ch==='\\r'){if(text[i+1]==='\n'){}else{row.push(field);field='';if(row.some(x=>x.trim()))rows.push({cells:row,line:rowLine});row=[];closedQuote=false;line++;rowLine=line;}}
   else{if(closedQuote&&!/[ \\t]/.test(ch))errors.push('Línea '+line+': caracteres después de comilla de cierre.');else if(!closedQuote)field+=ch;}
  }
 }
 if(quoted)errors.push('CSV truncado: comilla abierta sin cierre (línea '+rowLine+').');
 row.push(field);if(row.some(x=>x.trim()))rows.push({cells:row,line:rowLine});
 if(!rows.length)return{records:[],errors:['CSV vacío.']};
 const header=rows.shift().cells.map(x=>x.trim().replace(/^\uFEFF/,''));
 const required=['category','source_id','path','blob_sha'];
 const normalized=header.map(x=>x.toLowerCase());
 const duplicate=normalized.filter((x,i)=>x&&normalized.indexOf(x)!==i);
 if(duplicate.length)errors.push('Cabeceras duplicadas: '+[...new Set(duplicate)].join(', '));
 const missing=required.filter(x=>!normalized.includes(x));
 if(missing.length)errors.push('Faltan columnas obligatorias: '+missing.join(', '));
 if(errors.length)return{records:[],errors};
 const known=new Set(ARE_THEMES.map(x=>x[0]));
 const records=[],seenSourcePath=new Map(),seenExact=new Set();
 rows.forEach(({cells,line},idx)=>{
  if(cells.length!==header.length){errors.push('Línea '+line+': '+cells.length+' columnas; se esperaban '+header.length+'.');return;}
  const obj={};header.forEach((key,i)=>obj[key]=String(cells[i]||'').trim());
  if(!obj.category||!obj.source_id||!obj.path){errors.push('Línea '+line+': category, source_id y path son obligatorios.');return;}
  if(!known.has(obj.category)){errors.push('Línea '+line+': categoría desconocida '+obj.category+'.');return;}
  if(/[\x00-\x1F\x7F]/.test(obj.path)){errors.push('Línea '+line+': ruta contiene caracteres de control.');return;}
  if(obj.blob_sha&&! /^[a-fA-F0-9]{40}$|^[a-fA-F0-9]{64}$/.test(obj.blob_sha)){errors.push('Línea '+line+': blob_sha debe ser SHA-1 (40) o SHA-256 (64) hexadecimal, o vacío.');return;}
  const normalizedPath=areNormalizePath(obj.path),sourcePathKey=obj.source_id+'\\u0000'+normalizedPath,exactKey=sourcePathKey+'\\u0000'+obj.blob_sha;
  if(seenSourcePath.has(sourcePathKey)&&seenSourcePath.get(sourcePathKey)!==obj.blob_sha){errors.push('Línea '+line+': conflicto dentro de fuente; la misma ruta aparece con SHA diferentes.');return;}
  if(seenExact.has(exactKey)){errors.push('Línea '+line+': registro duplicado (misma fuente, ruta y SHA).');return;}
  seenSourcePath.set(sourcePathKey,obj.blob_sha);seenExact.add(exactKey);
  records.push(obj);
 });
 if(errors.length)return{records:[],errors};
 return{records,errors:[]};
}
function parseAreCsv(text){const result=areParseCsvDetailed(text);if(result.errors.length)throw new Error(result.errors.slice(0,5).join(' | ')+(result.errors.length>5?' | + '+(result.errors.length-5)+' errores adicionales':''));return result.records;}
function areCategoryCount(id){return areCandidates.filter(x=>x.category===id).length;}
function renderAreThemeCounts(){document.querySelectorAll('[data-theme]').forEach(el=>{const id=el.dataset.theme;const badge=el.querySelector('.are-empty');if(badge)badge.textContent=areCategoryCount(id)+' candidatos';});$('areThemeCount').textContent=ARE_THEMES.length+' categorías · '+areCandidates.length+' candidatos importados';}
function renderAreCandidateRows(id){const candidates=areCandidates.filter(c=>c.category===id);const detail=$('areThemeDetail');const shaFrequency=new Map();areCandidates.forEach(c=>{if(c.blob_sha)shaFrequency.set(c.blob_sha,(shaFrequency.get(c.blob_sha)||0)+1);});if(!detail)return;const table=candidates.length?'<table class="are-theme-candidate-table"><thead><tr><th>Fuente / ruta</th><th>Hash</th><th>Estado fuente</th><th>Revisión</th></tr></thead><tbody>'+candidates.map((c,i)=>'<tr><td><strong>'+esc(c.source_id||'—')+'</strong>'+((c.blob_sha&&shaFrequency.get(c.blob_sha)>1)?'<br><span class="are-empty">SHA duplicado ×'+shaFrequency.get(c.blob_sha)+'</span>':'')+'<br>'+esc(c.repo_type||'—')+'<br><span class="mono">'+esc(c.path)+'</span></td><td class="mono">'+esc(c.blob_sha||'—')+'</td><td>'+esc(c.git_status||'—')+'<br>'+esc(c.source_health||'—')+'</td><td><select class="are-review" data-review="'+i+'">'+['candidate','accepted','rejected','duplicate','conflict','pending'].map(v=>'<option value="'+v+'"'+(c.review_status===v?' selected':'')+'>'+v+'</option>').join('')+'</select></td></tr>').join('')+'</tbody></table>':'<p>No hay candidatos de esta categoría en el CSV importado.</p>';detail.innerHTML+='<h3 style="margin-top:14px">Candidatos de '+esc(id)+' ('+candidates.length+')</h3>'+table;detail.querySelectorAll('[data-review]').forEach(sel=>sel.onchange=()=>{const ix=Number(sel.dataset.review),record=candidates[ix];record.review_status=sel.value;renderAreThemeCounts();toast('Revisión actualizada en memoria de esta sesión. No se guardó en servidor.');});}
function importAreCsvFile(file){const reader=new FileReader();reader.onload=()=>{try{const result=areParseCsvDetailed(String(reader.result));if(result.errors.length)throw new Error(result.errors.slice(0,5).join(' | ')+(result.errors.length>5?' | + '+(result.errors.length-5)+' errores adicionales':''));const parsed=result.records;if(!parsed.length)throw new Error('CSV sin registros válidos.');areCandidates=parsed;renderAreThemes($('areThemeSearch')?.value||'');renderAreThemeCounts();$('areThemeImportStatus').textContent='CSV importado localmente: '+parsed.length+' registros. Datos en memoria del navegador; no persistidos.';toast('Candidatos importados: '+parsed.length);}catch(e){$('areThemeImportStatus').textContent='Importación rechazada; datos previos conservados: '+e.message;toast('CSV rechazado: '+e.message);}};reader.onerror=()=>{$('areThemeImportStatus').textContent='Importación rechazada: error de lectura del archivo.';toast('Error leyendo CSV');};reader.readAsText(file);}
function areNormalizePath(p){return String(p||'').trim().split(String.fromCharCode(92)).join('/').replace(/^\.\//,'').replace(/\/+/g,'/');}
function areBuildComparison(){
 const byPath=new Map(),bySha=new Map(),bySource=new Map();
 areCandidates.forEach(c=>{
  const path=areNormalizePath(c.path);
  if(path){if(!byPath.has(path))byPath.set(path,[]);byPath.get(path).push(c);}
  const sha=String(c.blob_sha||'').trim();
  if(sha){if(!bySha.has(sha))bySha.set(sha,[]);bySha.get(sha).push(c);}
  const source=String(c.source_id||'Unknown');
  if(!bySource.has(source))bySource.set(source,0);bySource.set(source,bySource.get(source)+1);
 });
 const divergences=[...byPath.entries()].filter(([path,items])=>new Set(items.map(x=>String(x.blob_sha||'').trim()).filter(Boolean)).size>1&&new Set(items.map(x=>String(x.source_id||'Unknown'))).size>1);
 const duplicates=[...bySha.entries()].filter(([sha,items])=>new Set(items.map(x=>String(x.source_id||'Unknown'))).size>1);
 const reviewCounts={};areCandidates.forEach(c=>{const k=c.review_status||'candidate';reviewCounts[k]=(reviewCounts[k]||0)+1;});
 return {divergences,duplicates,bySource,reviewCounts};
}
function renderAreComparison(){
 const panel=$('areThemeComparison');if(!panel)return;
 if(!areCandidates.length){panel.hidden=false;panel.innerHTML='<div class="are-theme-detail-title">Comparación de fuentes</div><p>Importa el CSV F1.6 primero. No hay datos para comparar.</p>';return;}
 const {divergences,duplicates,bySource,reviewCounts}=areBuildComparison();
 panel.hidden=false;
 const pathRows=divergences.map(([path,items])=>'<tr><td class="mono">'+esc(path)+'</td><td>'+items.map(c=>esc(c.source_id||'—')+' · '+esc(c.blob_sha||'sin SHA')).join('<br>')+'</td><td>'+items.map(c=>esc(c.review_status||'candidate')).join(' · ')+'</td></tr>').join('');
 const shaRows=duplicates.map(([sha,items])=>'<tr><td class="mono">'+esc(sha)+'</td><td>'+items.map(c=>esc(c.source_id||'—')+' · '+esc(areNormalizePath(c.path))).join('<br>')+'</td></tr>').join('');
 const sourceSummary=[...bySource.entries()].map(([source,count])=>'<span class="branch-tag">'+esc(source)+': '+count+'</span>').join(' ');
 const reviewSummary=Object.entries(reviewCounts).map(([state,count])=>'<span class="branch-tag">'+esc(state)+': '+count+'</span>').join(' ');
 const missingHash=areCandidates.filter(c=>!String(c.blob_sha||'').trim()).length,uniquePaths=new Set(areCandidates.map(c=>areNormalizePath(c.path)).filter(Boolean)).size,sourceCount=bySource.size;
 panel.innerHTML='<button class="btn" onclick="exportAreComparisonCsv()">Exportar informe de comparación CSV</button><div class="are-theme-detail-title">Comparación entre fuentes</div><p><strong>'+areCandidates.length+'</strong> candidatos · <strong>'+sourceCount+'</strong> fuentes · <strong>'+uniquePaths+'</strong> rutas normalizadas · <strong>'+missingHash+'</strong> sin SHA</p><p><strong>'+divergences.length+'</strong> rutas divergentes entre fuentes · <strong>'+duplicates.length+'</strong> SHA compartidos por fuentes diferentes.</p><h3>Conteo por fuente</h3><div>'+sourceSummary+'</div><h3>Estado de revisión</h3><div>'+reviewSummary+'</div><h3>Rutas divergentes (misma ruta normalizada, contenido distinto)</h3>'+(divergences.length?'<table class="are-theme-candidate-table"><thead><tr><th>Ruta</th><th>Fuente y SHA</th><th>Revisión</th></tr></thead><tbody>'+pathRows+'</tbody></table>':'<p>No se detectaron divergencias inter-fuente en el CSV.</p>')+'<h3>SHA compartidos entre fuentes (posibles duplicados exactos)</h3>'+(duplicates.length?'<table class="are-theme-candidate-table"><thead><tr><th>Blob SHA</th><th>Registros / procedencia</th></tr></thead><tbody>'+shaRows+'</tbody></table>':'<p>No hay grupos SHA compartidos entre fuentes.</p>')+'<p><strong>Alcance:</strong> igualdad literal de hashes suministrados y rutas normalizadas. No valida hashes ni equivalencia semántica; no toma decisiones automáticas de consolidación.</p>';
}
$('areThemeCompareBtn')?.addEventListener('click',renderAreComparison);$('areThemeLineageBtn')?.addEventListener('click',renderAreLineage);
function exportAreComparisonCsv(){
 if(!areCandidates.length){toast('Primero importa el CSV F1.6.');return;}
 const {divergences,duplicates}=areBuildComparison(),rows=[['finding_type','group_key','source_id','path','blob_sha','review_status']];
 divergences.forEach(([path,items])=>items.forEach(c=>rows.push(['path_divergence',path,c.source_id||'',areNormalizePath(c.path),c.blob_sha||'',c.review_status||'candidate'])));
 duplicates.forEach(([sha,items])=>items.forEach(c=>rows.push(['shared_sha',sha,c.source_id||'',areNormalizePath(c.path),sha,c.review_status||'candidate'])));
 const csv=rows.map(row=>row.map(v=>{const s=String(v??'');return (s.includes(',')||s.includes('"')||s.includes(String.fromCharCode(10)))?'"'+s.replace(/"/g,'""')+'"':s;}).join(',')).join(String.fromCharCode(10));
 const blob=new Blob([csv],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='ARE-SOURCE-COMPARISON-REPORT.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}

// ARE F1.7 — path-based module lineage. Data-derived; no canonical winner selection.
function areBuildLineage(){
 const groups=new Map();
 areCandidates.forEach(c=>{
  const path=areNormalizePath(c.path);if(!path)return;
  if(!groups.has(path))groups.set(path,[]);
  groups.get(path).push(c);
 });
 return [...groups.entries()].map(([path,items])=>{
  const sources=[...new Set(items.map(c=>String(c.source_id||'Unknown')))];
  const shas=[...new Set(items.map(c=>String(c.blob_sha||'').trim()).filter(Boolean))];
  const missing=items.filter(c=>!String(c.blob_sha||'').trim()).length;
  const status=shas.length>1&&sources.length>1?'DIVERGENCE':shas.length===1&&sources.length>1?'IDENTICAL_SHA':missing?'MISSING_SHA':'SINGLE_SOURCE';
  const review=[...new Set(items.map(c=>c.review_status||'candidate'))].join('|');
  return {path,items,sources,shas,missing,status,review};
  }).sort((a,b)=>({DIVERGENCE:0,IDENTICAL_SHA:1,MISSING_SHA:2,SINGLE_SOURCE:3}[a.status])-({DIVERGENCE:0,IDENTICAL_SHA:1,MISSING_SHA:2,SINGLE_SOURCE:3}[b.status])||a.path.localeCompare(b.path));
}
function renderAreLineage(){
 const panel=$('areThemeLineage'),out=$('areLineageReport');if(!panel||!out)return;
 panel.hidden=false;
 if(!areCandidates.length){out.innerHTML='<p>Importa CSV F1.6. No hay registros para formar genealogías.</p>';return;}
 const groups=areBuildLineage(),counts={DIVERGENCE:0,IDENTICAL_SHA:0,MISSING_SHA:0,SINGLE_SOURCE:0};
 groups.forEach(g=>counts[g.status]++);
 out.innerHTML='<p><strong>'+groups.length+'</strong> rutas · <strong>'+counts.DIVERGENCE+'</strong> divergentes · <strong>'+counts.IDENTICAL_SHA+'</strong> con SHA compartido · <strong>'+counts.MISSING_SHA+'</strong> con SHA faltante · <strong>'+counts.SINGLE_SOURCE+'</strong> sin comparación interfuente</p><table class="are-theme-candidate-table"><thead><tr><th>Ruta normalizada / fuentes</th><th>SHA distintos</th><th>Estado</th><th>Registros / revisión</th></tr></thead><tbody>'+groups.map(g=>'<tr><td><span class="mono">'+esc(g.path)+'</span><br>'+g.sources.map(esc).join(', ')+'</td><td>'+g.shas.length+' hashes'+(g.missing?' · '+g.missing+' sin SHA':'')+'<br>'+g.shas.map(s=>'<span class="mono">'+esc(s)+'</span>').join('<br>')+'</td><td><strong>'+g.status+'</strong></td><td>'+g.items.length+' registros<br>'+esc(g.review)+'</td></tr>').join('')+'</tbody></table><p><strong>Regla:</strong> no se elige automáticamente un ganador. Las rutas y hashes agrupados son indicios de genealogía, no autenticación ni cronología.</p>';
}
function exportAreLineageCsv(){
 if(!areCandidates.length){toast('Importa CSV F1.6 antes de exportar genealogía.');return;}
 const rows=[['path','source_id','blob_sha','lineage_status','review_status','missing_sha']];
 areBuildLineage().forEach(g=>g.items.forEach(c=>rows.push([g.path,c.source_id||'',c.blob_sha||'',g.status,c.review_status||'candidate',g.missing?'yes':'no'])));
 const csv=rows.map(row=>row.map(v=>{const s=String(v??'');return (s.includes(',')||s.includes('"')||s.includes(String.fromCharCode(10)))?'"'+s.replace(/"/g,'""')+'"':s;}).join(',')).join(String.fromCharCode(10));
 const blob=new Blob([csv],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='ARE-MODULE-LINEAGE.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
$('areLineageExportBtn')?.addEventListener('click',exportAreLineageCsv);

// Export button is rendered inside comparison panel; its inline handler survives panel refresh.

function exportAreCandidates(){const data=areCandidates,header=ARE_CSV_FIELDS;const lines=[header.join(',')].concat(data.map(r=>header.map(k=>{let v=String(r[k]||'').replace(/"/g,'""');return (v.includes(',')||v.includes('"')||v.includes(String.fromCharCode(10)))?'"'+v+'"':v;}).join(',')));const blob=new Blob([lines.join(String.fromCharCode(10))],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='ARE-F1.6-CANDIDATES-REVIEW.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
$('areThemeImportBtn')?.addEventListener('click',()=>$('areThemeCsvFile')?.click());
$('areThemeCsvFile')?.addEventListener('change',e=>{const f=e.target.files?.[0];if(f)importAreCsvFile(f);e.target.value='';});
$('areThemeExportBtn')?.addEventListener('click',exportAreCandidates);


function setModule(m){const themed=m==='ARE Temas';$('areThemesView').hidden=!themed;if(!themed&&$('areThemeComparison'))$('areThemeComparison').hidden=true;['graph-tools','graph-wrap','data-tabs','commit-table-wrap'].forEach(cls=>document.querySelectorAll('.'+cls).forEach(el=>el.style.display=themed?'none':''));$('currentModule').textContent=m;$('centerTitle').textContent=themed?'ARE — Cajas temáticas':m==='Genealogía'?'Genealogía — Árbol de ramas':m+' — Workspace';$('centerSubtitle').textContent=themed?'Diez categorías de extracción. Aún no hay resultados importados.':m==='Genealogía'?'Explora la relación entre ramas, commits, tags y puntos de convergencia.':'Sector visual preparado. Los datos reales se conectarán durante la implementación por módulos.';document.querySelectorAll('#topnav button').forEach(b=>b.classList.toggle('active',b.dataset.view===m));if(themed)renderAreThemes($('areThemeSearch')?.value||'');toast(themed?'ARE Temas · 0 candidatos reales cargados':'Sector UI: '+m+' · datos de muestra / integración pendiente');}
// Event wiring: only UI interactions; no Git writes or server calls.
$('repoSearch').addEventListener('input',renderRepos);$('branchSearch').addEventListener('input',renderBranches);$('commitSearch').addEventListener('input',()=>{page=1;renderTable()});$('repoSelect').addEventListener('change',()=>{activeRepo=$('repoSelect').selectedIndex;if(repos[activeRepo]?.branchNames){branches=deriveBranchesFromInventory(repos[activeRepo]);filteredBranches=new Set(branches.map(b=>b.name));syncRepoSelect();}renderRepos();renderBranches();renderGraph();renderTable();renderInspector()});$('branchSelect').addEventListener('change',()=>toast('Branch UI seleccionada: '+$('branchSelect').value+' (no checkout ejecutado)'));
$('topnav').addEventListener('click',e=>{let b=e.target.closest('button[data-view]');if(b)setModule(b.dataset.view)});$('dataTabs').addEventListener('click',e=>{let b=e.target.closest('button[data-table]');if(!b)return;activeTable=b.dataset.table;document.querySelectorAll('#dataTabs button').forEach(x=>x.classList.toggle('active',x===b));toast('Vista '+b.textContent.trim()+' seleccionada. Integración de datos pendiente.')});document.querySelectorAll('.inspector-tabs button').forEach(b=>b.addEventListener('click',()=>setInspect(b.dataset.inspect)));
$('zoomIn').onclick=()=>{zoom=Math.min(160,zoom+10);$('zoomValue').textContent=zoom+'%';renderGraph()};$('zoomOut').onclick=()=>{zoom=Math.max(60,zoom-10);$('zoomValue').textContent=zoom+'%';renderGraph()};$('historyRange').oninput=e=>{$('historyRange').title=e.target.value+'% de historia';if(inventoryLoaded&&typeof renderGraphReal==='function')renderGraphReal({});};document.querySelectorAll('[data-event]').forEach(cb=>cb.onchange=renderGraph);$('rowsSelect').onchange=()=>{page=1;renderTable()};$('nextPage').onclick=()=>{let count=getFiltered().length,max=+$('rowsSelect').value;if(page*max<count){page++;renderTable()}};$('prevPage').onclick=()=>{if(page>1){page--;renderTable()}};$('selectAll').onchange=e=>document.querySelectorAll('.rowcheck').forEach(c=>c.checked=e.target.checked);
$('refreshBtn').onclick=()=>toast('UI refrescada. No se consultó ni modificó ningún repositorio.');$('reloadBtn').onclick=()=>toast('Recarga visual solicitada. Datos mock permanecen.');$('inventoryBtn').onclick=()=>{let input=document.createElement('input');input.type='file';input.accept='.json,application/json';input.onchange=()=>{if(input.files&&input.files[0])importInventoryFile(input.files[0]);};input.click();};$('addRepoBtn').onclick=()=>openModal('Incorporar repositorio',`<p>UI de incorporación preparada (modo lectura).</p><label>Ruta local<input placeholder="/ruta/al/repositorio"></label><p>La incorporación real se implementará en un sector posterior, con validaciones y sin operaciones destructivas.</p>`);$('filterBtn').onclick=()=>toast('Filtros locales UI disponibles abajo.');$('fullScreenBtn').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen?.();$('closeModal').onclick=()=>$('modal').classList.add('hidden');$('modal').addEventListener('click',e=>{if(e.target===$('modal'))$('modal').classList.add('hidden')});$('globalSearch').addEventListener('input',e=>{if(e.target.value){$('commitSearch').value=e.target.value;renderTable()}});document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();$('globalSearch').focus()}if(e.key==='Escape')$('modal').classList.add('hidden')});document.querySelectorAll('.fold').forEach(b=>b.onclick=()=>{let id=b.dataset.fold;$(id).classList.toggle('collapsed')});$('collapseLeft').onclick=()=>document.querySelector('.left-content').classList.toggle('collapsed');$('graphView').onchange=e=>toast(e.target.value+' (visualización UI)');$('modeSelect').onchange=e=>toast(e.target.value+' seleccionado');
renderRepos();renderBranches();renderGraph();renderTable();renderInspector();

/* ARE REAL GENEALOGY SNAPSHOT IMPORT — no Git operations, client-side only. */
function parseAreDiagnostic(text){
 const sections={branches:[],tags:[],commits:[],worktrees:[],head:'',refs:[]};
 let mode='';
 for(const raw of text.split(/\r?\n/)){
  const line=raw.trimEnd();
  if(line.startsWith('=== HEAD ===')){mode='head';continue}
  if(line.startsWith('=== BRANCH REF -> SHA ===')){mode='branches';continue}
  if(line.startsWith('=== TAG -> SHA ===')){mode='tags';continue}
  if(line.startsWith('=== COMMIT GRAPH DATA ===')){mode='commits';continue}
  if(line.startsWith('=== WORKTREES ===')){mode='worktrees';continue}
  if(line.startsWith('=== GIT STATUS ===')){mode='';continue}
  if(!line.trim())continue;
  if(mode==='head'){sections.head=line.trim().replace(/^refs\/(heads|remotes)\//,'');continue}
  if(mode==='branches'||mode==='tags'){
   const parts=line.split('\t'); if(parts.length>=3 && /^[a-f0-9]{40}$/i.test(parts[1])){
    const name=parts[0],objectSha=parts[1],peeledSha=parts[2]||'',type=parts[3]||'commit';
    const sha=(mode==='tags'&&/^[a-f0-9]{40}$/i.test(peeledSha))?peeledSha:objectSha;
    const kind=(mode==='tags'&&type==='tag')?'tag':(mode==='tags'?'ref':'branch');
    const item={name,sha,objectSha,peeledSha,type,kind};
    if(mode==='tags'&&type==='tag')sections.tags.push(item);else if(mode==='branches')sections.branches.push(item);
    sections.refs.push(item);
   } continue;
  }
  if(mode==='commits'){
   const p=line.split('\x1f');
   if(p.length>=5 && /^[a-f0-9]{40}$/i.test(p[0])) sections.commits.push({hash:p[0],parents:(p[1]||'').split(' ').filter(Boolean),date:p[2],author:p[3],message:p[4],branch:'',tag:'',refs:[],tags:[],state:'Snapshot',stateClass:'pending',files:[],added:null,removed:null,evidence:false});
  }
  if(mode==='worktrees' && line.startsWith('worktree '))sections.worktrees.push(line.slice(9));
 }
 if(!sections.commits.length)throw new Error('No se encontró sección COMMIT GRAPH DATA o formato no reconocido.');
 const map=new Map(sections.commits.map(c=>[c.hash,c]));
 sections.refs.forEach(ref=>{const c=map.get(ref.sha);if(c){if(ref.kind==='tag')c.tags.push(ref.name);else c.refs.push(ref.name);}});
 sections.commits.forEach(c=>{c.branch=c.refs[0]||'Snapshot ancestry';c.tag=c.tags[0]||'';});
 return sections;
}
function importGenealogySnapshot(file){
 const reader=new FileReader();
 reader.onload=()=>{
  try{
   const parsed=parseAreDiagnostic(String(reader.result));
   commits=parsed.commits;refSnapshot=parsed.refs;tagSnapshot=parsed.tags;snapshotHead=parsed.head;
   branches=parsed.branches.map((r,i)=>({name:r.name,color:colors[i%colors.length],head:r.name===parsed.head,sha:r.sha}));
   if(!branches.length)branches=[{name:'Snapshot ancestry',color:colors[0],head:true}];
   filteredBranches=new Set(branches.map(b=>b.name));
   selectedCommit=0;page=1;inventoryLoaded=true;
   renderBranches();renderRepos();renderGraphReal(parsed);renderTableReal();renderInspectorReal();
   $('tableStatus').textContent=`Snapshot Git: ${commits.length} commits · ${parsed.branches.length} refs de ramas · ${parsed.tags.length} tags · relaciones por SHA`;
   toast(`Snapshot cargado: ${commits.length} commits, ${parsed.branches.length} ramas y ${parsed.tags.length} tags.`);
  }catch(err){toast('Importación de genealogía fallida: '+(err.message||err));}
 };
 reader.onerror=()=>toast('No se pudo leer el archivo.');
 reader.readAsText(file);
}
function selectedRefReachability(){
 const allHashes=new Set(commits.map(c=>c.hash));
 if(filteredBranches.size===branches.length)return allHashes;
 const byHash=new Map(commits.map(c=>[c.hash,c]));
 const stack=branches.filter(b=>filteredBranches.has(b.name)&&b.sha&&byHash.has(b.sha)).map(b=>b.sha);
 const reachable=new Set();
 while(stack.length){const h=stack.pop();if(reachable.has(h))continue;const c=byHash.get(h);if(!c)continue;reachable.add(h);(c.parents||[]).forEach(p=>{if(allHashes.has(p)&&!reachable.has(p))stack.push(p);});}
 return reachable;
}
function renderGraphReal(parsed){
 const svg=$('branchGraph');
 const showCommits=document.querySelector('[data-event="commits"]')?.checked!==false;
 const showEdges=document.querySelector('[data-event="merges"]')?.checked!==false;
 const allSorted=commits.slice().sort((a,b)=>(Date.parse(a.date||0)||0)-(Date.parse(b.date||0)||0)||a.hash.localeCompare(b.hash));
 const reachable=selectedRefReachability();
 const all=allSorted.filter(c=>reachable.has(c.hash));
 const slider=$('historyRange'),pct=slider?Number(slider.value||100):100;
 const windowSize=Math.max(1,Math.round(all.length*pct/100));
 const start=Math.max(0,all.length-windowSize);
 const list=all.slice(start),hashSet=new Set(list.map(c=>c.hash));
 const byHash=new Map(list.map(c=>[c.hash,c])),children=new Map(),indegree=new Map();
 list.forEach(c=>{children.set(c.hash,[]);indegree.set(c.hash,0)});
 list.forEach(c=>(c.parents||[]).forEach(p=>{if(hashSet.has(p)){children.get(p).push(c.hash);indegree.set(c.hash,indegree.get(c.hash)+1)}}));
 const time=c=>Date.parse(c.date||0)||0;
 const ready=list.filter(c=>indegree.get(c.hash)===0).sort((a,b)=>time(a)-time(b)||a.hash.localeCompare(b.hash));
 const topo=[],degree=new Map(indegree);
 while(ready.length){const c=ready.shift();topo.push(c);for(const h of children.get(c.hash)||[]){degree.set(h,degree.get(h)-1);if(degree.get(h)===0){const next=byHash.get(h);if(next){ready.push(next);ready.sort((a,b)=>time(a)-time(b)||a.hash.localeCompare(b.hash));}}}}
 if(topo.length<list.length){const seen=new Set(topo.map(c=>c.hash));list.slice().sort((a,b)=>time(a)-time(b)||a.hash.localeCompare(b.hash)).forEach(c=>{if(!seen.has(c.hash))topo.push(c)});}
 // Lane assignment is driven by actual ref-to-SHA anchors. Unanchored commits inherit
 // the lane of their first parent; shared ancestors are placed between their lanes.
 const refList=(refSnapshot||[]).filter(r=>r.kind!=='tag'&&hashSet.has(r.sha)&&filteredBranches.has(r.name));
 const laneNames=refList.map(r=>r.name),refLane=new Map(refList.map((r,i)=>[r.sha,i]));
 const laneCandidates=new Map();
 refList.forEach((r,i)=>{const stack=[r.sha],seen=new Set();while(stack.length){const h=stack.pop();if(seen.has(h))continue;seen.add(h);if(!hashSet.has(h))continue;if(!laneCandidates.has(h))laneCandidates.set(h,[]);laneCandidates.get(h).push(i);const c=byHash.get(h);(c?.parents||[]).forEach(ph=>{if(hashSet.has(ph))stack.push(ph)});}});
 const laneOf=new Map();
 topo.forEach(c=>{
  const direct=laneCandidates.get(c.hash)||[];
  if(direct.length){const sorted=direct.slice().sort((a,b)=>a-b);laneOf.set(c.hash,sorted[Math.floor((sorted.length-1)/2)]);return;}
  const parentLanes=(c.parents||[]).map(h=>laneOf.get(h)).filter(Number.isInteger);
  if(parentLanes.length){parentLanes.sort((a,b)=>a-b);laneOf.set(c.hash,parentLanes[Math.floor((parentLanes.length-1)/2)]);}else laneOf.set(c.hash,laneNames.length?laneNames.length:0);
 });
 const laneCount=Math.max(1,laneNames.length||1);
 const left=48,top=36,dx=34,dy=62,width=Math.max(900,left+Math.max(1,topo.length-1)*dx+80),height=Math.max(280,top+laneCount*dy+55);
 const laneColors=['#20e887','#1688ff','#ffbd27','#bc70ff','#ff54a8','#00d8ff','#72e0a4','#f08a52'];
 const pos=new Map();topo.forEach((c,i)=>{const lane=Math.max(0,Math.min(laneCount-1,laneOf.get(c.hash)||0));pos.set(c.hash,{x:left+i*dx,y:top+lane*dy,color:laneColors[lane%laneColors.length],lane});});
 let markup='';for(let lane=0;lane<laneCount;lane++){const y=top+lane*dy;markup+=`<path d="M20 ${y} H${width-20}" stroke="#24415c" stroke-width="1" opacity=".35" fill="none"/>`;}
 if(showEdges)topo.forEach(c=>{const child=pos.get(c.hash);(c.parents||[]).forEach(ph=>{const parent=pos.get(ph);if(!parent||!child)return;const merge=(c.parents||[]).length>1;const curve=Math.max(10,Math.min(120,(child.x-parent.x)*.22));markup+=`<path d="M${parent.x} ${parent.y} C${parent.x+curve} ${parent.y}, ${child.x-curve} ${child.y}, ${child.x} ${child.y}" stroke="${merge?'#ffc83d':parent.color}" stroke-width="${merge?2.3:1.5}" opacity=".75" fill="none"/>`;});});
 if(showCommits)topo.forEach(c=>{const p=pos.get(c.hash),idx=commits.indexOf(c),selected=idx===selectedCommit,merge=(c.parents||[]).length>1,r=selected?10:merge?8:5.5,color=merge?'#ffc83d':p.color;markup+=`<g class="gene-node" data-node-commit="${idx}" tabindex="0" role="button" aria-label="Commit ${esc(c.hash)}"><circle cx="${p.x}" cy="${p.y}" r="${r}" fill="${selected?'#00d8ff':'#102438'}" stroke="${selected?'#00d8ff':color}" stroke-width="2.2"/><title>${esc(c.hash+' · '+c.message)}</title></g>`;});
 svg.setAttribute('viewBox',`0 0 ${width} ${height}`);svg.setAttribute('width',width);svg.setAttribute('height',height);svg.style.width=width+'px';svg.style.height=height+'px';svg.style.transform=`scale(${zoom/100})`;svg.style.transformOrigin='top left';svg.innerHTML=markup;
 svg.querySelectorAll('[data-node-commit]').forEach(n=>{const pick=()=>{selectedCommit=Number(n.dataset.nodeCommit);renderTableReal();renderInspectorReal();renderGraphReal(parsed);};n.addEventListener('click',pick);n.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();pick();}});});
 const status=$('tableStatus');if(status)status.textContent=`Genealogía real: ${topo.length} commits visibles · ${laneCount} carriles · refs ${filteredBranches.size}/${branches.length} · ventana ${start+1}–${start+topo.length} de ${all.length} seleccionados (${commits.length} total)`;
}
function renderTableReal(){
 const body=$('commitTable').querySelector('tbody'),q=$('commitSearch').value.toLowerCase();
 const rows=commits.filter(c=>`${c.hash} ${c.message} ${c.author} ${c.branch}`.toLowerCase().includes(q));
 const max=Number($('rowsSelect').value)||7,start=(page-1)*max,visible=rows.slice(start,start+max);
 body.innerHTML=visible.map(c=>{const idx=commits.indexOf(c);return `<tr data-commit="${idx}" class="${idx===selectedCommit?'selected':''}"><td><input type="checkbox" class="rowcheck"></td><td class="mono" title="${c.hash}">${c.hash.slice(0,10)}</td><td title="${esc(c.message)}">${esc(c.message.slice(0,60))}</td><td>${esc(c.author)}</td><td>${esc(c.date||'Fecha no disponible')}</td><td><span class="branch-tag">${esc(c.refs.join(', ')||'Sin ref asignada')}</span></td><td>${c.tags.length?esc(c.tags.join(', ')):'—'}</td><td><span class="state pending">Snapshot</span></td></tr>`}).join('');
 body.querySelectorAll('tr').forEach(tr=>tr.onclick=e=>{if(e.target.type==='checkbox')return;selectedCommit=+tr.dataset.commit;renderTableReal();renderInspectorReal();renderGraphReal({});});
 $('pageInfo').textContent=`${start+1}–${Math.min(start+visible.length,rows.length)} de ${rows.length} commits`;
}
function renderInspectorReal(){
 const c=commits[selectedCommit];if(!c){$('inspectorContent').innerHTML=card('Genealogía','Sin commit seleccionado.');return;}
 const parents=c.parents.length?c.parents.join(', '):'(raíz)'; const refs=c.refs.join(', ')||'(sin ref directa)'; const tags=c.tags.join(', ')||'(sin tag)';
 $('inspectorContent').innerHTML=card('Commit real · '+c.hash,`<p><strong>Hash:</strong> <span class="mono">${esc(c.hash)}</span></p><p><strong>Mensaje:</strong> ${esc(c.message)}</p><p><strong>Autor:</strong> ${esc(c.author)}</p><p><strong>Fecha:</strong> ${esc(c.date||'No disponible en el diagnóstico')}</p><p><strong>Padres:</strong> <span class="mono">${esc(parents)}</span></p><p><strong>Hijos en snapshot:</strong> ${commits.filter(x=>Array.isArray(x.parents)&&x.parents.includes(c.hash)).length}</p><p><strong>Refs directas:</strong> ${esc(refs)}</p><p><strong>Tags directos:</strong> ${esc(tags)}</p><p><strong>HEAD snapshot:</strong> ${esc(snapshotHead||'No identificado')}</p><p><strong>Origen:</strong> Diagnóstico Git importado, snapshot de lectura</p><p><strong>Evidencia:</strong> No calculada por ARE; solo datos capturados</p>`);
}
const originalInventoryHandler=$('inventoryBtn').onclick;
$('inventoryBtn').onclick=()=>{
 const inp=document.createElement('input');inp.type='file';inp.accept='.txt,.json,application/json,text/plain';
 inp.onchange=()=>{const f=inp.files?.[0];if(!f)return;if(f.name.toLowerCase().endsWith('.txt'))importGenealogySnapshot(f);else originalInventoryHandler();};
 inp.click();
};



/* ARE LOCAL REPOSITORY DISCOVERY + LOAD (real data, READ-ONLY) */
const ARE_LOCAL_API='/api';
async function areLocalApi(path,opts={}){const response=await fetch(ARE_LOCAL_API+path,{...opts,headers:{'Content-Type':'application/json',...(opts.headers||{})}});const payload=await response.json().catch(()=>({error:'Respuesta no JSON'}));if(!response.ok)throw new Error(payload.error||('HTTP '+response.status));return payload;}
function areSetStatus(msg){const el=$('tableStatus');if(el)el.textContent=msg;}
async function areDiscoverRepos(){try{areSetStatus('Buscando repositorios Git en las raíces configuradas…');const data=await areLocalApi('/discover');const list=data.repositories||[];if(!list.length){areSetStatus('Descubrimiento real: 0 repositorios.');toast('No se encontraron repositorios. Revisa las raíces configuradas al iniciar ARE.');return;}openModal('Repositorios Git descubiertos',`<p class="muted">Encontrados ${list.length} repositorios reales. Selecciona uno para cargar su historia local (solo lectura).</p><div class="are-discovered-list">${list.map(r=>`<div class="repo-card"><h3>${esc(r.name||'Repositorio')}</h3><div class="repo-path mono">${esc(r.path||'')}</div><div class="repo-meta"><span>${esc(r.branch||'sin rama')} · ${Number(r.refs_count||0)} refs</span><span>${esc(r.status||'')}</span></div><button class="btn primary are-load-repo" data-are-path="${esc(r.path||'')}">Cargar este repositorio</button></div>`).join('')}</div>`);document.querySelectorAll('.are-load-repo').forEach(btn=>btn.onclick=()=>areLoadRepo(btn.dataset.arePath));areSetStatus(`Descubrimiento real completado: ${list.length} repositorios encontrados.`);}catch(err){areSetStatus('API local no disponible: '+err.message);toast('No se pudo conectar a ARE local API. Inicia el servicio local y vuelve a descubrir.');}}
async function areLoadRepo(path){try{if(!path)throw new Error('Ruta vacía');areSetStatus('Cargando repositorio Git real…');const data=await areLocalApi('/load',{method:'POST',body:JSON.stringify({path})});if(!data.loaded)throw new Error('El servicio no confirmó la carga');const refs=data.refs||[],heads=(data.branches||[]).map(r=>({name:r.name,sha:r.sha,subject:r.subject,head:r.name===data.branch}));const tags=refs.filter(r=>r.type==='tag'||r.name.startsWith('refs/tags/')).map(r=>({...r,kind:'tag'}));const loadedCommits=(data.recent_commits||[]).map(c=>({hash:c.sha,parents:c.parents||[],date:c.date||'',author:c.author||'',message:c.subject||'',branch:'',tag:'',refs:[],tags:[],state:'Local Git',stateClass:'pending',files:[],added:null,removed:null,evidence:false}));const map=new Map(loadedCommits.map(c=>[c.hash,c]));refs.forEach(r=>{const c=map.get(r.sha);if(c){if(r.type==='tag'||r.name.startsWith('refs/tags/'))c.tags.push(r.name.replace(/^refs\/tags\//,''));else c.refs.push(r.name.replace(/^refs\/(heads|remotes)\//,''));}});loadedCommits.forEach(c=>{c.branch=c.refs[0]||'Sin ref directa';c.tag=c.tags[0]||'';});commits=loadedCommits;repos=[{name:data.name,path:data.path,branch:data.branch,refs:data.refs_count||refs.length,status:'Loaded · READ ONLY',branchNames:heads.map(b=>b.name),worktrees:0,changes:0,remotes:data.remotes||[]}];activeRepo=0;branches=heads.map((b,i)=>({name:b.name,color:colors[i%colors.length],head:b.head,sha:b.sha}));if(!branches.length)branches=[{name:'HEAD',color:colors[0],head:true,sha:data.head}];filteredBranches=new Set(branches.map(b=>b.name));refSnapshot=refs.map(r=>({name:r.name,sha:r.sha,kind:r.type==='tag'?'tag':'branch'}));tagSnapshot=tags;snapshotHead=data.branch;selectedCommit=0;page=1;inventoryLoaded=true;syncRepoSelect();renderRepos();renderBranches();renderGraphReal(data);renderTableReal();renderInspectorReal();$('modal').classList.add('hidden');areSetStatus(`Repositorio real cargado: ${data.name} · ${commits.length} commits recientes (historia ${data.commit_counts?.all||'?'}; límite API ${data.recent_commits_limit||100}).`);toast(`Cargado ${data.name}: ${commits.length} commits recientes · solo lectura`);}catch(err){areSetStatus('Error de carga Git: '+err.message);toast('Carga rechazada: '+err.message);}}
$('refreshBtn').onclick=areDiscoverRepos;$('reloadBtn').onclick=areDiscoverRepos;$('addRepoBtn').onclick=areDiscoverRepos;
