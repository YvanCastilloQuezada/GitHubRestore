# ARE — MO-12I Integration v1

## Integration decision

MO-12I is a native subsystem of ARE under `are/intelligence/mo12i/`.
ARE owns the central CLI and coordinates intelligence capabilities.

## Integrated modules

| Module | Responsibility |
|---|---|
| ingest | Report registration, structural detection, raw JSON preservation, SHA-256 |
| compare | Comparability gate, file delta, proposed delta records |
| evolution | Lifecycle transitions, events, temporal projection |
| mo12g_adapter | Loss-preserving graph normalization and integrity metadata |
| mo12g_lineage | Relationship provenance enrichment |
| util | Stable IDs, JSON I/O, SHA-256 |

## Central CLI

`are intelligence ingest`
`are intelligence normalize-mo12g`
`are intelligence enrich-lineage`

## Evidence policy

- Candidate capabilities remain candidates.
- DIRECT, DIRECT_WITH_ENDPOINT_CONTEXT, INFERRED_FROM_ENDPOINTS,
  MULTI_SOURCE, UNRESOLVED and MISSING_ENDPOINT remain distinct.
- A local SHA-256 is an integrity digest, not an authenticity proof.
- Inferred endpoint provenance is not equivalent to direct evidence.
- Lifecycle transitions that require evidence must retain that gate.
- FROZEN requires explicit human authorization.

## Scope

The integration does not implement semantic topic extraction,
function-level intelligence, runtime verification, repository acquisition,
selective transplant, pruning or reconstruction. Those remain separate
ARE capabilities to be developed and connected.

## Test provenance

The four original MO-12I test files are retained in
`tests/intelligence/mo12i/`. They had passed in the source package
before integration. They are not represented as rerun by this commit.
