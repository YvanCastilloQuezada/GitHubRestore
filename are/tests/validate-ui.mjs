import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';

const html = readFileSync('are/ui/v4/index.html', 'utf8');
const js = readFileSync('are/ui/v4/app.js', 'utf8');
const css = readFileSync('are/ui/v4/styles.css', 'utf8');

assert.match(html, /id="areThemesView"/, 'thematic section is present');
assert.match(html, /id="areThemeComparison"/, 'comparison panel exists');
assert.match(html, /id="areThemeImportBtn"/, 'CSV intake control exists');
assert.match(js, /function parseAreCsv\(/, 'CSV parser exists');
assert.match(js, /function areBuildComparison\(/, 'cross-source comparison exists');
assert.match(js, /function renderAreComparison\(/, 'comparison view exists');
assert.match(js, /function exportAreComparisonCsv\(/, 'comparison report export exists');
assert.match(js, /function renderAreThemeCounts\(/, 'category count rendering exists');
assert.match(css, /\.are-theme-candidate-table/, 'candidate table styling exists');
assert.match(js, /review_status/, 'review-state tracking exists');
assert.match(js, /No se guardó en servidor|no persistidos|Session-only/i, 'review data is labeled nonpersistent');
assert.match(html, /READ ONLY/, 'UI retains read-only label');

const duplicateFunctionNames = [...js.matchAll(/function\s+([A-Za-z_$][\w$]*)\s*\(/g)].map(m=>m[1]).filter((n,i,a)=>a.indexOf(n)!==i);
assert.deepEqual(duplicateFunctionNames, [], 'no duplicate named function declarations');
console.log('ARE UI structural checks passed.');
