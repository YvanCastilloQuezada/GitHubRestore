# ARE F1.21 — Repository genealogy inventory from verified mirror

**Date:** 2026-11-29  
**Source:** Verified scratch mirror cloned from SRC-02 bundle. SRC-06 bundle is byte-identical and retained as a duplicate origin record.  
**Scope:** Metadata and tree inventory only; no candidate code evaluated or restored.

## Verified baseline

- Both bundles have identical SHA-256: `7a25cfbb55c83d36c067868c4371a99cb6ae63cb29f2d7ba90f91aa05e342c11`.
- 134 refs imported into scratch mirror.
- 2,762 objects in pack.
- Full `git fsck --full --no-reflogs` passed.
- Main commit: `45fd21a6b41f67e2d25bffac1f8b7e236cc6555e`.
- `origin/main` tree has 379 files.

## Ref population

- 104 remote-tracking refs (including `origin/HEAD` symbolic pointer).
- 30 tags.
- 0 local branch heads in original acquisition; remote refs preserved in bundle.
- Major branch families: `feat` (44), `docs` (26), `fix` (3), `test` (1), plus `main` and other refs. Counts are based on the 104 remote-tracking refs, excluding `origin/HEAD` and the main ref as applicable; this is a naming-prefix inventory, not a branch quality score.


## Top-level `origin/main` tree

`.dockerignore`, `.env.example`, `.github`, `.gitignore`, `DEMO_SCRIPT_V2.md`, `DEMO_SCRIPT_V3.md`, `Dockerfile`, `LICENSE`, `PHASE_4_5_ARCHITECTURE.md`, `Procfile`, `README.md`, `api`, `data`, `demo-kit`, `docs`, `entrypoint.sh`, `examples`, `pyproject.toml`, `railway.json`, `render.yaml`, `requirements.txt`, `runtime.txt`, `scripts`, `src`, `tests`.


## Timeline evidence

The later tag series `sims-dei-2.10` through `sims-dei-2.15` is clustered on 2026-09-17 UTC. Remote branch tips include commits through 2026-09-30 (committer dates). This establishes a branch/tag snapshot with a broad active development set and late-September refs, but does not establish which branch is technically superior.


## Next comparison sequence

1. Establish branch-tip commit ancestry relative to `origin/main` (ahead/behind and merge-base) without checkout.
2. Cluster branches by shared merge-base and distinct commit sets; identify duplicate or near-duplicate branches.
3. Inventory unique path and file-change footprints for each candidate branch, then prioritize thematic areas.
4. Compare tests with implementation changes before any recovery proposal.

## Decision

- Verified mirror is the analysis baseline.
- SRC-02 and SRC-06 are confirmed duplicate bundle payloads; preserve both provenance records but store one payload deduplicated by checksum.
- No merge, promotion, cherry-pick, deployment, or source restoration has been performed.