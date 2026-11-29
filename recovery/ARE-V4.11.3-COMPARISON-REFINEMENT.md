# ARE V4.11.3 — Comparison refinement

- Divergence detection now requires the same normalized path, different non-empty hashes, and at least two distinct source IDs. Same-source file variations no longer inflate inter-copy divergence.
- Shared SHA groups now require at least two distinct source IDs; repeats inside one source are excluded from the inter-source duplicate count.
- Path normalization trims whitespace, converts backslashes to slashes, removes leading ./, and collapses repeated separators.
- Comparison panel reports counts by source and review-state totals.
- Candidate review statuses are displayed alongside each divergence.

Limitations: CSV-supplied source IDs and hashes are treated as data, not authenticated evidence. This is source-inspected implementation; browser runtime validation has not yet occurred.