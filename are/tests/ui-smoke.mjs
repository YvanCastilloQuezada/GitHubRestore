import { chromium } from 'playwright';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const browser=await chromium.launch({headless:true});
try{
 const page=await browser.newPage();
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.goto(pathToFileURL(resolve('are/ui/v4/index.html')).href);
 // Theme grid is intentionally hidden until its navigation sector is opened.
 await page.locator('#topnav button[data-view="ARE Temas"]').click();
 await page.waitForSelector('#areThemeGrid .are-theme-card');
 if(await page.locator('#areThemeGrid .are-theme-card').count()!==10)throw new Error('Expected ten thematic cards');
 await page.locator('#areThemeLineageBtn').click();
 if(await page.locator('#areThemeLineage').isHidden())throw new Error('Lineage panel did not open');
 const sha1='a'.repeat(40),sha2='b'.repeat(40),sha3='c'.repeat(40);
 const csv='category,source_id,source_root,repo_type,path,matched_terms,git_status,blob_sha,source_health,review_status\n'+
 'GEOMETRY_KERNEL,SRC-01,/a,local,src/kernel.py,geom,tracked,'+sha1+',ok,candidate\n'+
 'GEOMETRY_KERNEL,SRC-02,/b,github,src\\\\kernel.py,geom,tracked,'+sha2+',ok,candidate\n'+
 'GEOMETRY_KERNEL,SRC-03,/c,github,src/kernel.py,geom,tracked,'+sha1+',ok,candidate\n'+
 'ARCHITECTURE_DESIGN,SRC-04,/d,local,"src/design,core.py",design,tracked,'+sha3+',ok,candidate\n'+
 'BIM_DIGITAL_TWIN,SRC-05,/e,local,src/twin.ifc,twin,tracked,,ok,candidate\n'+
 'BIM_DIGITAL_TWIN,SRC-06,/f,github,src/twin.ifc,twin,tracked,,ok,candidate\n'+
 'ARCHITECTURE_DESIGN,SRC-07,/g,local,src/shared.py,shared,tracked,'+sha1+',ok,candidate\n'+
 'ARCHITECTURE_DESIGN,SRC-08,/h,github,src/shared.py,shared,tracked,'+sha1+',ok,candidate\n';
 const upload=async(name,content)=>{await page.locator('#areThemeImportBtn').click();await page.locator('#areThemeCsvFile').setInputFiles({name,mimeType:'text/csv',buffer:Buffer.from(content)});};
 await upload('synthetic.csv',csv);
 await page.waitForFunction(()=>document.querySelector('#areThemeImportStatus')?.textContent?.includes('8 registros'));
 await page.locator('#areThemeCompareBtn').click();
 const comparison=await page.locator('#areThemeComparison').innerText();
 if(!comparison.includes('1 rutas divergentes'))throw new Error('Expected exactly one divergent path');
 if(!comparison.includes('shared')&&!comparison.includes('duplic'))throw new Error('Expected shared SHA summary in comparison');
 await page.locator('#areThemeLineageBtn').click();
 const lineage=await page.locator('#areLineageReport').innerText();
 for(const status of ['DIVERGENCE','IDENTICAL_SHA','MISSING_SHA'])if(!lineage.includes(status))throw new Error('Lineage missing classification '+status);
 // Defect cases must be rejected and must not replace the last valid intake.
 const header='category,source_id,source_root,repo_type,path,matched_terms,git_status,blob_sha,source_health,review_status\n';
 const defects=[
  ['missing-required-header.csv','category,source_id,path\nGEOMETRY_KERNEL,SRC-01,src/a.py\n','Faltan columnas obligatorias'],
  ['duplicate-header.csv',header.replace('source_id,source_root','source_id,source_id,source_root'),'Cabeceras duplicadas'],
  ['wrong-column-count.csv',header+'GEOMETRY_KERNEL,SRC-01,/a,local,src/a.py,geom\n','columnas; se esperaban'],
  ['unknown-category.csv',header+'NO_SUCH_CATEGORY,SRC-01,/a,local,src/a.py,geom,tracked,'+sha1+',ok,candidate\n','categoría desconocida'],
  ['invalid-sha.csv',header+'GEOMETRY_KERNEL,SRC-01,/a,local,src/a.py,geom,tracked,not-a-hash,ok,candidate\n','blob_sha debe ser'],
  ['unclosed-quote.csv',header+'GEOMETRY_KERNEL,SRC-01,/a,local,"unterminated path,geom,tracked,'+sha1+',ok,candidate\n','comilla abierta sin cierre'],
  ['duplicate-record.csv',header+'GEOMETRY_KERNEL,SRC-01,/a,local,src/a.py,geom,tracked,'+sha1+',ok,candidate\nGEOMETRY_KERNEL,SRC-01,/a,local,src/a.py,geom,tracked,'+sha1+',ok,candidate\n','registro duplicado'],
  ['same-source-conflict.csv',header+'GEOMETRY_KERNEL,SRC-01,/a,local,src/a.py,geom,tracked,'+sha1+',ok,candidate\nGEOMETRY_KERNEL,SRC-01,/a,local,src/a.py,geom,tracked,'+sha2+',ok,candidate\n','conflicto dentro de fuente']
 ];
 for(const [name,content,expected] of defects){await upload(name,content);await page.waitForFunction(()=>document.querySelector('#areThemeImportStatus')?.textContent?.startsWith('Importación rechazada'));const status=await page.locator('#areThemeImportStatus').innerText();if(!status.includes(expected))throw new Error(name+' failed expected diagnostic: '+status);if(!status.includes('datos previos conservados'))throw new Error(name+' did not preserve valid prior dataset');}
 if(errors.length)throw new Error('Browser errors: '+errors.join('; '));
 console.log('ARE F1.9 Playwright functional test passed: valid import, quoted commas, path normalization, comparison, three lineage classes, and six rejected defective CSV cases.');
}finally{await browser.close();}
