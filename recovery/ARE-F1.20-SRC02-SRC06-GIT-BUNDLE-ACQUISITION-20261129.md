# ARE F1.20 — SRC-02 / SRC-06: Git bundle acquisition protocol

**Date:** 2026-11-29  
**Status:** Probe verified; acquisition script prepared. No source modifications.

## F1.19 re-analysis

The SHA-256 of the uploaded F1.19 probe archive matches the accompanying checksum. The archive contains only the three expected report files.

### New finding

Both SRC-02 and SRC-06 are **not empty Git repositories**. They each contain a Git object store of about 34 MB, including a packfile and index, plus loose objects.

| Evidence | SRC-02 | SRC-06 |
|---|---:|---:|
| `.git/HEAD` | points to `refs/heads/main` | points to `refs/heads/main` |
| Remote-tracking refs listed | 104 | 104 |
| Tags listed | 30 | 30 |
| Local branches | 0 | 0 |
| Ref rows from `show-ref` | 134 | 134 |
| Loose object file names | 75 | 75 |
| Pack artifacts | pack + idx + rev | pack + idx + rev |
| Object store size | approx. 34 MB | approx. 34 MB |
| Git status | unborn local main; origin/main gone | unborn local main; origin/main gone |

### Copy identity evidence

Comparisons performed on the report text:
- The full set of ref/hash rows is identical: 134/134.
- The loose object filename set is identical: 75/75.
- Both show the same pack artifact name.
- This strongly supports SRC-02 and SRC-06 being duplicate copies of the same Git metadata/object store, not two independent histories.

### Important correction

The previous F1.19 preliminary interpretation (“HEAD unresolved / possibly empty”) was incomplete. The safe probe shows `HEAD` points to `refs/heads/main`, but there is no local branch commit. Remote-tracking refs and tags exist, and a packfile exists. These are **potentially recoverable Git objects**.

We still have not verified pack integrity or connectivity. Ref names/hashes and object filenames are metadata, not proof that all referenced objects are present.

## F1.20 next test

A read-only script has been prepared. It:
1. Runs read-only status, ref counts and object-store counts.
2. Runs `git fsck --connectivity-only --no-reflogs` (read-only).
3. Creates Git bundles with `git bundle create --all` into a separate output directory outside the source repositories.
4. Verifies each bundle and records the bundle heads.
5. Packages only the bundles, reports, and checksums. It does **not** include `.git/config`, remote URLs, or source working-tree files.

No checkout, reset, fetch, pull, gc, repack, commit, or merge is performed. If bundle creation fails, script stops under `set -e` and preserves its output for diagnosis.

## Decision

- SRC-02 and SRC-06 move from `METADATA_ONLY / CONTENT_NOT_ACQUIRED` to **`GIT_OBJECT_STORE_PRESENT / BUNDLE_ACQUISITION_PENDING`**.
- Treat them as one likely duplicate lineage for prioritization, while preserving both source-origin records.
- Do not select either as a winner yet.
- No code recovery or consolidation until bundle verification and object connectivity results are reviewed.
