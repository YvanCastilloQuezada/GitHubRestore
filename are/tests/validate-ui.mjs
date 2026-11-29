import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';

const html = readFileSync('are/ui/v4/index.html', 'utf8');
const js = readFileSync('are/ui/v4/app.js', 'utf8');
const css = readFileSync('are/ui/v4/styles.css', 'utf8');

assert.match(html, /id="areThemesView"/, 'thematic section is present');
assert.match(html, /id="areThemeComparison"/, 'comparison panel exists');
assert.match(html, /id="areThemeImportBtn"/, 'CSV intake control exists');
assert.match(js, /function parseAreCsv\(/, 'CSV parser exists');
assert.match(js, /function areParseCsvDetailed\(/, 'detailed CSV diagnostics exist');
assert.match(js, /Cabeceras duplicadas/, 'duplicate headers are rejected');
assert.match(js, /Faltan columnas obligatorias/, 'required headers are checked');
assert.match(js, /blob_sha debe ser SHA-1/, 'SHA format validation exists');
assert.match(js, /datos previos conservados/, 'failed imports preserve prior dataset');
assert.match(js, /registro duplicado/, 'duplicate source-path records are rejected');
assert.match(js, /conflicto dentro de fuente/, 'same-source path conflicts are rejected');
assert.match(js, /function areBuildComparison\(/, 'cross-source comparison exists');
assert.match(js, /function renderAreComparison\(/, 'comparison view exists');
assert.match(js, /function exportAreComparisonCsv\(/, 'comparison report export exists');
assert.match(js, /function renderAreThemeCounts\(/, 'category count rendering exists');
assert.match(css, /\.are-theme-candidate-table/, 'candidate table styling exists');
assert.match(js, /review_status/, 'review-state tracking exists');
assert.match(js, /No se guardó en servidor|no persistidos|Session-only/i, 'review data is labeled nonpersistent');
assert.match(html, /READ ONLY/, 'UI retains read-only label');

assert.match(js, /function areBuildLineage\\(/, 'lineage grouping exists');
assert.match(js, /function renderAreLineage\\(/, 'lineage panel render exists');
assert.match(js, /function exportAreLineageCsv\\(/, 'lineage CSV export exists');
assert.match(js, /areThemeLineageBtn.*renderAreLineage/, 'lineage control is wired');
assert.match(html, /id="areThemeLineageBtn"/, 'lineage button exists');
assert.match(html, /id="areThemeLineage"/, 'lineage panel exists');

assert.match(js, /function areBuildLineage\\(/, 'lineage grouping exists');
assert.match(js, /function renderAreLineage\\(/, 'lineage report renderer exists');
assert.match(js, /function exportAreLineageCsv\\(/, 'lineage export exists');
assert.match(js, /areThemeLineageBtn.*renderAreLineage/, 'lineage button is wired');
assert.match(html, /id="areThemeLineageBtn"/, 'lineage button exists');
assert.match(html, /id="areThemeLineage"/, 'lineage report panel exists');
assert.match(js, /DIVERGENCE/, 'divergence classification exists');
assert.match(js, /IDENTICAL_SHA/, 'identical-hash classification exists');
assert.match(js, /MISSING_SHA/, 'missing-hash classification exists');

console.log('ARE UI structural checks passed.');
