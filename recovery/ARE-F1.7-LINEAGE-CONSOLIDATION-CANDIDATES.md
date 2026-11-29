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
