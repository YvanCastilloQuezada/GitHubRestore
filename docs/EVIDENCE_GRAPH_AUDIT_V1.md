# ARE — Evidence Graph Audit v1

## Purpose

The Evidence Graph Audit is a read-only ARE module. It evaluates structural
integrity and the correspondence between original capability candidate
entities, CAPNODE projections, and CAPLINK relationships.

It does not construct graphs, modify source reports, authenticate evidence,
or prove that a capability works at runtime.

## Representation model

The audit distinguishes:

- Candidate entity: original `capability_candidate` node.
- Projection: node whose identifier begins with `CAPNODE-`.
- Candidate link: relationship connecting a CAPNODE projection to its
  original candidate entity.

A projection is not an additional functional capability.

For the reconciled MO-12G case, the expected counts are:

| Representation | Expected count |
|---|---:|
| Original candidate entities | 48 |
| CAPNODE projections | 48 |
| CAPLINK relationships | 48 |
| Resolved projection-to-entity mappings | 48 |
| Invalid candidate links | 0 |

## Integrity checks

The module checks:

- Duplicate node identifiers.
- Duplicate edge identifiers.
- Malformed and dangling edges.
- CAPNODE source entity resolution.
- Uniqueness of projection-to-entity mappings.
- CAPLINK direction and endpoint correspondence.
- Presence of source provenance fields.

Missing provenance is reported as a finding. Broken references and invalid
candidate mappings are structural issues.

## Status policy

- `FAIL`: one or more structural integrity issues were detected.
- `PASS_WITH_LIMITATIONS`: no structural integrity issue was detected.

The module always reports `production_readiness: NO_GREEN`. A structurally
consistent graph is not proof of runtime functionality or production readiness.

## Safety

The graph is loaded as input and never rewritten. The audit result is a
separate data structure. The source graph and its evidence reports remain
unchanged.
