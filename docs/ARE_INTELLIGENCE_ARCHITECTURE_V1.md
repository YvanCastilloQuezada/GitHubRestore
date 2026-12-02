# ARE Intelligence Architecture — V1

## 1. Mission

ARE is a software recovery, intelligence, reconstruction and selective evolution engine.

It is not merely a Git auditor, commit viewer, archive or repository copier.

Its success criterion is to discover a historical component, understand its identity and dependencies, extract it into ARE-BOX, reconstruct it and demonstrate its behavior through reproducible tests.

AGK is the first recovery case for building and validating ARE. It is not the final purpose of ARE.

## 2. Target architecture

### Stage 1 — Source Acquisition
Acquire and register repositories, mirrors, branches, commits, files and evidence sources. Preserve source identity and provenance.

### Stage 2 — Intelligence Engine
Identify topics, functions, capabilities, relationships, dependencies and evolution across repositories and history.

A topic is not equivalent to a branch, commit or folder. A topic may span multiple branches, commits and files.

Potential evidence:
- Imports and dependency references.
- Symbols, functions, classes and modules.
- Commit history and diffs.
- Working-tree changes.
- Tests and test-to-code relationships.
- Semantic similarity.
- Direct and inferred relationships.

### Stage 3 — Evidence and Trust Engine
Record evidence, provenance, integrity, confidence and limitations. Preserve the distinction between direct evidence and inferred relationships.

Structural consistency is not proof of runtime behavior or independent provenance authentication.

### Stage 4 — ARE-BOX
Provide a controlled workspace for thematic extraction, grouping, comparison, selection, transplant and pruning.

Every recovered item must retain its source evidence and origin.

### Stage 5 — Reconstruction Engine
Resolve dependencies, reconstruct candidate components, apply necessary corrections and execute tests in an isolated environment.

A candidate must not be marked operational merely because its files were copied or its imports were resolved.

### Stage 6 — ARE UI
Expose source selection, intelligence exploration, evidence review, ARE-BOX operations and reconstruction results.

## 3. Existing component responsibilities

### MO-12G — Unified Evidence/Capability Graph
Provides a static graph representation of entities and relationships. Direct and inferred relationships must remain distinguishable.

The graph is not, by itself, a complete topic-intelligence engine or runtime execution environment.

### MO-12I — Ingestion and lifecycle evidence
Provides report ingestion, preservation of source JSON, hashing, comparability checks, file-level differences and lifecycle/event information.

Its current capabilities must not be described as complete semantic topic intelligence.

### ARE core
Orchestrates acquisition, intelligence, evidence, extraction, reconstruction and user-facing workflows. It should reuse MO-12G and MO-12I responsibilities rather than duplicate them.

## 4. Current implementation versus target

Implemented and exercised in the current ARE repository:
- Local Git inventory through scan.
- Structural evidence graph audit through graph-audit.
- Automated tests for those capabilities.

Not yet established as implemented:
- Full repository acquisition.
- Topic Intelligence and Function Intelligence.
- Semantic component comparison.
- Historical reconstruction.
- ARE-BOX extraction and selective transplant.
- Automated pruning.
- Dependency-complete reconstruction.
- Runtime certification.

These are target capabilities, not current implementation claims.

## 5. Engineering acceptance rule

Every capability must have:
1. Defined input and output contracts.
2. Implementation code.
3. Automated tests.
4. Documentation.
5. Reproducible execution evidence.
6. Explicit limitations and failure behavior.

No evidence, no green status.

## 6. First vertical recovery objective: AGK

1. Acquire historical source versions.
2. Establish file and commit provenance.
3. Identify AGK topics, functions and dependencies.
4. Compare candidate versions.
5. Extract the selected component into ARE-BOX.
6. Close dependencies and reconstruct in isolation.
7. Execute adversarial and regression tests.
8. Preserve evidence and the recovery manifest.

The objective is to prove that ARE performs the recovery, not to assemble AGK manually outside ARE and label the result an ARE success.
