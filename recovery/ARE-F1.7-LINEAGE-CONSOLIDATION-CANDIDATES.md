# ARE — F1.7 Lineage and Consolidation Candidates

## Purpose
F1.7 adds a first-pass module genealogy view derived from imported F1.6 CSV candidate records. It is a comparison aid, not a consolidation authority.

## Lineage groups
Records are grouped by normalized path. Each group shows:
- normalized path
- source IDs present
- distinct non-empty SHA values
- missing-SHA records
- review status distribution

## Interpretation rules
- A path with multiple non-empty SHAs across distinct source IDs is a divergence candidate.
- A shared SHA across distinct sources indicates byte-identical content candidates.
- Missing SHA prevents exact-content comparison.
- A matching path alone does not prove semantic equivalence.
- No source is ranked as newest or canonical: the current CSV schema has no reliable chronology or provenance authentication.

## Output
The browser view can export a lineage CSV for offline analysis. Review choices remain in browser memory only and are not persisted. CSV data is user-supplied and not authenticated.

## GitHub Actions validation
The workflow runs JavaScript syntax validation and static structural checks on pull requests and pushes to this working branch. It does not execute a browser, test the DOM interactively, verify CSV behavior end-to-end, access server copies, or provide cryptographic source authentication. Green CI is limited to these checks.

## Running checks from GitHub

The `ARE V4 UI validation` workflow runs automatically on pushes to `are/v4.11-thematic-hub` (when ARE UI/test files change) and on pull requests targeting `main`. It executes `node --check are/ui/v4/app.js` and the static structural smoke test `node are/tests/validate-ui.mjs` on Ubuntu with Node 24. In GitHub, open the repository's **Actions** tab, select the workflow run, and inspect each step. A green run means syntax and structural assertions passed only; it is not browser behavior validation. For the first CI run, inspect the Actions result before treating it as evidence.


## F1.8 preparation — CI strengthening

Static CI assertions now explicitly check the F1.7 lineage grouping, rendering, CSV export, control wiring, panel existence, and the four classification tokens. These are source-level checks, not functional execution of the classifier against synthetic data. F1.8 should replace/add them with unit tests against extracted pure functions and browser tests.
