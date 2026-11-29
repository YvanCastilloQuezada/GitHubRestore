# ARE F1.10 — Duplicate Records & Intra-source Conflicts

This increment builds on F1.9 intake integrity.

## New rules
- Detect duplicate tuples of `source_id + normalized path + blob_sha`.
- Detect a single source declaring the same normalized path with different blob hashes.
- Reject the entire intake for either condition, preserving previously accepted data.
- Same normalized path with different hashes across different sources remains a legitimate cross-source divergence candidate, not an intake error.

## Added browser fixtures
- Repeated exact source/path/hash row is rejected.
- Same source/path with different SHA is rejected.
- Prior valid import remains intact after each rejection.

## Scope
Synthetic data only. Browser tests are authored but not considered executed until an observed run is available. No source repository or server was modified.
