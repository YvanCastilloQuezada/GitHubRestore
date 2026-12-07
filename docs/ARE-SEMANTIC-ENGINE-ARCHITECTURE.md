# ARE — Canonical Semantic Engine Route

**Status:** architecture map for the v0.3 integration branch  
**Repository:** `YvanCastilloQuezada/GitHubRestore`  
**Branch at documentation time:** `integrate/are-intelligence-v03`  
**Baseline commit:** `2b5717edcf07aa88b8c46142ac6111c97831eaab`

This document fixes the verified source paths and the order in which the semantic engine must be inspected, hardened, and used. It is an architecture map, not a certification of production readiness.

## 1. Canonical source map

The code-intelligence subsystem is located under `are/intelligence/code/`.

| Responsibility | Canonical path | Verified public entry points / role |
|---|---|---|
| Data models and stable IDs | `are/intelligence/code/models.py` | `CodeSymbol`, `CodeImport`, `CodeCall`, `CodeAnalysis`, `stable_id()` |
| Git object access | `are/intelligence/code/git_reader.py` | `GitObjectReader`, `SourceBlob`, `TreeEntry` |
| TypeScript project analysis | `are/intelligence/code/project.py` | `analyze_typescript_project()` |
| Python source analysis | `are/intelligence/code/python.py` | Python analyzer (inspect its exports before changing it) |
| TypeScript source analysis | `are/intelligence/code/typescript.py` and `typescript_project_adapter.cjs` | TypeScript compiler adapter and semantic extraction |
| Semantic graph | `are/intelligence/code/semantic_graph.py` | `build_semantic_graph()`, `validate_semantic_graph()` |
| Declaration genealogy | `are/intelligence/code/genealogy.py` | `compare_semantic_graphs()` |
| Unified graph schema | `are/intelligence/unified_graph/schema.py` | `inspect_schema()` and required schema keys |
| Unified graph validation | `are/intelligence/unified_graph/validator.py` | `validate_graph()` |
| Unified graph provenance projection | `are/intelligence/unified_graph/provenance.py` | `describe_node()`, `describe_edge()` |
| Unified graph loading and queries | `are/intelligence/unified_graph/loader.py`, `queries.py` | Graph loading and read/query operations |
| Evidence/capability graph audit | `are/evidence_graph.py` | `audit_graph()`, `audit_graph_file()` |
| MO-12I ingestion/evolution | `are/intelligence/mo12i/` | Separate normalization, ingestion, comparison, evolution and lineage adapters |
| CLI integration | `are/cli.py`, plus subsystem CLIs | Existing command registration and dispatch |

Do not create `are/intelligence/semantic_graph.py`, `genealogy.py`, `project.py`, `git_reader.py`, or `models.py`. Those guessed paths are wrong. The canonical files are in the `code/` subpackage.

## 2. Semantic processing route

The verified TypeScript route is:

1. **Select a repository revision and paths.**
2. **Read immutable Git objects** with `GitObjectReader`.
   - Resolve the requested revision to a commit.
   - Enumerate the commit tree.
   - Read selected blobs.
   - Preserve repository, commit, path, Git blob object ID, SHA-256 content digest and byte size in source evidence.
3. **Analyze the TypeScript project** with `analyze_typescript_project()`.
   - Require a configured TypeScript compiler.
   - Decode selected source blobs as UTF-8.
   - Invoke the Node adapter with a timeout.
   - Return repository/commit/source provenance and dependency summaries.
   - Current implementation explicitly sets `production_readiness = NO_GREEN`.
4. **Build the semantic graph** with `build_semantic_graph()`.
   - Requires schema `ARE_TYPESCRIPT_PROJECT_0.1` and a commit.
   - Creates file, declaration and call-site nodes and relationship edges.
   - Requires TypeChecker declaration identity for declarations.
   - Distinguishes resolved calls from unresolved calls and targets outside the selected project.
5. **Validate semantic graph structure** with `validate_semantic_graph()`.
   - Checks node/edge identity uniqueness and endpoint existence.
   - Enforces CALL_SITE → DECLARATION semantics for CALLS edges.
   - Enforces exactly one CALLS edge for a RESOLVED call site and none for unresolved call sites.
6. **Compare two semantic graph snapshots** with `compare_semantic_graphs()`.
   - Requires distinct base and target commits.
   - Uses unique exact-content fingerprints first.
   - Uses unique rename fingerprints as correspondence evidence, not identity.
   - Uses same path, qualified name and kind for modified-declaration correspondence.
   - Blocks non-unique matches as ambiguous rather than silently selecting one.
7. **Pass evidence to the wider graph layer only after validation.**
   - Unified graph schema and validator are separate from the code semantic graph validator.
   - Evidence graph audit is structural and read-only; it is not proof of runtime behavior or independently authenticated provenance.

The Python analyzer exists as a separate language path. Do not assume that the TypeScript project pipeline automatically analyzes Python or that both language outputs currently share one project-level semantic graph contract. Verify adapter/schema compatibility before designing cross-language genealogy.

## 3. Tests mapped to responsibilities

The existing test tree contains these relevant suites:

- `tests/intelligence/code/test_python.py`
- `tests/intelligence/code/test_typescript.py`
- `tests/intelligence/code/test_project.py`
- `tests/intelligence/code/test_git_reader.py`
- `tests/intelligence/code/test_semantic_identity.py`
- `tests/intelligence/code/test_semantic_scopes.py`
- `tests/intelligence/code/test_semantic_resolution.py`
- `tests/intelligence/code/test_declaration_fingerprints.py`
- `tests/intelligence/code/test_semantic_graph.py`
- `tests/intelligence/code/test_semantic_graph_integrity.py`
- `tests/intelligence/code/test_genealogy.py`
- `tests/intelligence/unified_graph/test_unified_graph.py`
- `tests/test_evidence_graph.py`
- `tests/test_cli_graph_audit.py`

Baseline recorded on the local working tree before this document:

- Semantic suites: **116 passed**.
- Full suite: **138 passed**.
- Python 3.14.4; pytest 9.0.2.
- `coverage` module was not installed, so no coverage percentage was measured.
- Git working tree was clean on `integrate/are-intelligence-v03`.

These results prove that the existing tests passed at that baseline. They do not certify untested adversarial cases, coverage, scale, or end-to-end recovery of AGK.

## 4. Hardening route — ordered, no parallel redesign

### H0 — Freeze the baseline
- Preserve the passing test baseline.
- Record the exact commit, Python/Node/TypeScript versions and test commands.
- Keep all experiments on a dedicated branch; do not rewrite the v0.3 baseline.

### H1 — Git source and input boundary
Target: `git_reader.py`, `project.py`, their tests.
- Adversarial revision strings and option-like inputs.
- Absolute paths, traversal segments, NULs, unusual UTF-8 paths and symlink/submodule entries.
- Large blobs, very large trees, repeated paths and resource exhaustion.
- Timeout behavior and malformed Git output.
- Verify that provenance hashes are recomputed from bytes and tied to the resolved commit and blob object.

### H2 — Language analysis and declaration identity
Target: `python.py`, `typescript.py`, `models.py`, adapters and identity/scope/resolution tests.
- Homonymous declarations in different modules/scopes.
- Overloads, nested declarations, re-exports, aliases and shadowing.
- Deterministic IDs across repeated runs.
- Parser/compiler version changes and malformed source.
- Distinguish unresolved, ambiguous and resolved references; never promote ambiguity to a confirmed dependency.

### H3 — Semantic graph integrity
Target: `semantic_graph.py` and its tests.
- Duplicate file paths and declaration IDs.
- Missing/invalid declaration identity.
- Dangling and contradictory call edges.
- Duplicate call sites, cross-file references and references outside the analyzed path set.
- Deterministic graph output under reordered input.
- Validate all node and edge shapes, not only the currently enforced CALLS invariants.

### H4 — Declaration genealogy
Target: `genealogy.py`, fingerprint generation and `test_genealogy.py`.
- Exact fingerprint collisions and duplicates on either side.
- Rename fingerprint collisions and false continuity.
- Forks, split/merge histories, moves, overload changes and kind changes.
- Same name/location with incompatible semantics.
- Ambiguity must block automatic selection; confidence labels alone are not sufficient evidence.

### H5 — Provenance and unified graph
Target: `unified_graph/schema.py`, `validator.py`, `provenance.py`, loader and evidence graph tests.
- Check provenance structure and binding to source revision/content, not merely field presence.
- Validate endpoint types, relation semantics, lineage states and temporal consistency.
- Detect duplicate identities, dangling edges and contradictory source pointers.
- Keep code semantic graph and capability/evidence graph schemas distinct unless an explicit, tested adapter maps between them.

### H6 — Recovery-grade validation
Use AGK as a held-out target only after H1–H5:
- Ingest multiple known AGK revisions.
- Reconstruct declaration genealogy across those revisions.
- Explain every selected candidate with source commit, path, blob hash, declaration fingerprint and dependency evidence.
- Reject ambiguous candidates.
- Rebuild the selected component in an isolated workspace and run its relevant tests.
- Produce a reproducible recovery report.

## 5. Current confirmed limitations and guardrails

These are grounded in the inspected implementation, not assumptions about missing functionality:

1. `analyze_typescript_project()` is explicitly TypeScript-specific and requires a configured TypeScript compiler.
2. The semantic graph builder currently requires `ARE_TYPESCRIPT_PROJECT_0.1`.
3. The builder requires TypeChecker declaration identity; absence is a hard error.
4. The code evidence graph and unified capability graph use different schemas and validators.
5. `are/evidence_graph.py` explicitly states that provenance is checked for presence, not independently authenticated.
6. The project analyzer and semantic graph currently mark production readiness as `NO_GREEN`.
7. The recorded test baseline has no measured coverage percentage.

These are reasons to harden and connect the existing layers, not reasons to duplicate them.

## 6. Operating rules

- No merge, release or production-green declaration from passing unit tests alone.
- No automatic candidate promotion when genealogy or provenance is ambiguous.
- No source repository mutation during acquisition/analysis.
- Every recovered component must retain source commit, path, blob identity, content hash, dependency evidence, test results and reconstruction instructions.
- A missing test or missing evidence is **unknown**, not proof that the behavior is absent.
- Do not repeat a route/path inventory unless the branch or repository revision changes.

## 7. Next execution unit

Start with H1, not with a general audit. Read the complete implementation and tests for `git_reader.py` and `project.py`; design adversarial tests first, then implement only demonstrated gaps. Preserve the 138-test baseline and report the delta after each isolated change.
