# ARKI Recovery Engine (ARE)

ARE is a local-first software recovery, intelligence and reconstruction engine.

Its purpose is to discover, understand, evaluate and selectively recover software components from historical repositories and evidence sources. ARE preserves provenance and distinguishes verified facts from inferences.

## Current implementation — version 0.1.1

### Git inventory: scan
- Discovers repositories within user-supplied roots.
- Groups linked worktrees.
- Enumerates local and remote-tracking branches.
- Records working-tree status and hashes changed files.
- Redacts sensitive remote URL values.
- Produces JSON and Markdown inventory reports.
- Does not refresh remote references.

### Evidence graph audit: graph-audit
- Reads a MO-12G-compatible JSON evidence graph.
- Checks node and edge identifiers.
- Detects dangling edges and invalid candidate links.
- Distinguishes candidate entities from CAPNODE projections.
- Checks projection resolution and provenance presence.
- Writes a separate JSON audit report without modifying the source graph.

PASS_WITH_LIMITATIONS means the implemented structural checks passed. It does not certify runtime functionality, semantic correctness or independently authenticated provenance.

Production readiness remains NO_GREEN.

## Target architecture

1. Source Acquisition.
2. Intelligence Engine.
3. Evidence and Trust Engine.
4. ARE-BOX.
5. Reconstruction Engine.
6. ARE UI.

MO-12G supplies the static evidence and capability graph. MO-12I supplies ingestion and lifecycle evidence. ARE must orchestrate these capabilities and implement the missing thematic intelligence, selective recovery and reconstruction workflows.

## Current limitations

The current commands do not implement complete repository acquisition, Topic Intelligence, Function Intelligence, semantic component comparison, historical reconstruction, ARE-BOX extraction, selective transplant, pruning or runtime certification.

These are target capabilities, not completed implementation claims.

## Tests

Run the complete pytest suite from the repository root:

    python3 -m pytest -q

Run unittest-based tests from the repository root:

    python3 -m unittest discover -s tests -v

Unittest discovery does not automatically execute pytest function-based tests.

## Safety

The inventory and graph-audit commands are read-only with respect to source repositories and graph inputs. Reports are written separately. No structural pass may be represented as proof of runtime functionality or production readiness.

## ARE Intelligence Engine — MO-12I

MO-12I is integrated inside `are/intelligence/mo12i/`; it is not a
separate installation or independent application.

The integrated subsystem provides report ingestion, structural
detection, comparability gates, conservative file deltas, lifecycle
events, MO-12G graph normalization and relationship lineage enrichment.

Central CLI:

- `are intelligence ingest REPORT.json --out ingest.json`
- `are intelligence normalize-mo12g --input GRAPH.json --output ADAPTER.json`
- `are intelligence enrich-lineage --input ADAPTER.json --output LINEAGE.json`

The Python APIs for comparison and lifecycle evolution remain available
inside `are.intelligence.mo12i`.

MO-12I preserves candidate-only status and distinguishes direct
provenance from endpoint-inferred lineage. These operations do not
establish runtime behavior or production readiness.
