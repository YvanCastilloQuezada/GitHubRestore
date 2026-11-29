import { chromium } from 'playwright';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const browser=await chromium.launch({headless:true});
try{
 const page=await browser.newPage();
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.goto(pathToFileURL(resolve('are/ui/v4/index.html')).href);
 await page.waitForSelector('#areThemeGrid .are-theme-card');
 if(await page.locator('#areThemeGrid .are-theme-card').count()!==10)throw new Error('Expected ten thematic cards');
 await page.locator('#areThemeLineageBtn').click();
 if(await page.locator('#areThemeLineage').isHidden())throw new Error('Lineage panel did not open');
 await page.locator('#areThemeImportBtn').click();
 const csv='category,source_id,source_root,repo_type,path,matched_terms,git_status,blob_sha,source_health,review_status\nGEOMETRY_KERNEL,SRC-01,/a,local,src/kernel.py,geom,tracked,aaaa,ok,candidate\nGEOMETRY_KERNEL,SRC-02,/b,github,src\\kernel.py,geom,tracked,bbbb,ok,candidate\nGEOMETRY_KERNEL,SRC-03,/c,github,src/kernel.py,geom,tracked,aaaa,ok,candidate\n';
 await page.locator('#areThemeCsvFile').setInputFiles({name:'synthetic.csv',mimeType:'text/csv',buffer:Buffer.from(csv)});
 await page.waitForFunction(()=>document.querySelector('#areThemeImportStatus')?.textContent?.includes('3 registros'));
 await page.locator('#areThemeCompareBtn').click();
 if(!await page.locator('#areThemeComparison').isVisible())throw new Error('Comparison panel not visible');
 if(!await page.locator('#areThemeComparison').innerText().then(t=>t.includes('1 rutas divergentes')))throw new Error('Synthetic comparison should show path divergence');
 await page.locator('#areThemeLineageBtn').click();
 if(!await page.locator('#areThemeLineage').innerText().then(t=>t.includes('DIVERGENCE')))throw new Error('Lineage classification not displayed');
 if(errors.length)throw new Error('Browser errors: '+errors.join('; '));
 console.log('ARE Playwright smoke test passed: thematic cards, CSV intake, divergence, lineage rendering.');
}finally{await browser.close();}
