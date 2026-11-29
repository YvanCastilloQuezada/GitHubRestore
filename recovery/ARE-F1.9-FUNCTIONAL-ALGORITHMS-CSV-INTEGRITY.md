# ARE F1.9 — Functional Algorithms & CSV Integrity

## Purpose
F1.9 hardens the thematic CSV intake and tests ARE's current comparison/lineage algorithms through browser-driven interaction using synthetic data only.

## Import contract
- CSV parser handles BOM, quoted commas, escaped quotes, and multiline quoted fields.
- Required headers: `category`, `source_id`, `path`, `blob_sha`.
- Duplicate headers and missing required headers are rejected.
- Every data row must have the exact header column count.
- Category must match one of ARE's ten thematic categories.
- Source ID and path must be nonempty.
- Path control characters are rejected.
- Hash is either empty (explicit evidence debt) or valid hexadecimal SHA-1 (40 chars) / SHA-256 (64 chars).
- A defective import is rejected as a whole; previously imported records remain in memory.
- Parser reports up to five diagnostics plus the remaining error count.

## Functional browser cases
- Successful intake with quoted comma in a path.
- Windows and POSIX path normalization.
- One divergent path across three sources.
- Identical SHA shared across multiple sources.
- Missing SHA classification (no green status).
- Reject missing header, duplicate header, row-width mismatch, unknown category, malformed SHA, and unclosed quote.
- Rejected imports must not destroy the previously accepted data.

## Limits / evidence
All data are synthetic. This is not an audit of the nine server roots. The Playwright test is authored but only considered executed if a CI log is observed. No merges, server modifications, or deployment occur.
