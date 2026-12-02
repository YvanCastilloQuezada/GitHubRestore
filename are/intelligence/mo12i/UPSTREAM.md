# MO-12I integration provenance

Integrated source: ARE-MO12I-MVP-v0.1.1
Original package: are-mo12i-mvp
Original version: 0.1.1

MO-12I is integrated as an ARE intelligence subsystem.
The original module boundaries and relative imports are preserved.

Included capabilities:
- Report ingestion and structural report detection.
- Comparability gate and conservative file-level delta.
- Capability lifecycle transitions and event projection.
- MO-12G graph normalization.
- MO-12G relationship lineage enrichment.
- Stable identifiers and SHA-256 utilities.

Safety:
- Candidate capabilities remain unverified.
- DIRECT and inferred lineage retain distinct meanings.
- Hashes establish integrity of local bytes, not authenticity.
- No repository mutation, Git operation, merge, transplant or pruning
  is performed by these modules.

The original MO-12I tests are retained under tests/intelligence/mo12i.
Their previous successful execution is documented; this integration
does not claim that they were rerun in this commit.
