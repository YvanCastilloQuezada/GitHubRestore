# ARE F1.20 — Bundle integrity and duplicate confirmation

**Date:** 2026-11-29  
**Scope:** Verification of the uploaded SRC-02/SRC-06 bundle package. Verification was performed on isolated temporary copies only.

## 1. Package integrity

- Uploaded archive: `ARE-F1.20-GIT-BUNDLES.tar.gz` (~65 MB)
- Archive members: `SRC-02.bundle`, `SRC-06.bundle`, `SRC-02.txt`, `SRC-06.txt`, `SHA256SUMS`
- No unexpected archive member or path was present.
- Internal `SHA256SUMS` verified: both bundle checksums pass.
- SRC-02 and SRC-06 bundle SHA-256 are identical: `7a25cfbb55c83d36c067868c4371a99cb6ae63cb29f2d7ba90f91aa05e342c11`.

## 2. Bundle verification

Both bundles passed `git bundle verify` when checked in a scratch bare repository. Each bundle declares 134 refs and complete history.

A scratch mirror clone of SRC-02 was created from the bundle (not from the server/source paths). `git fsck --full --no-reflogs` completed without reported integrity errors.

- refs imported into scratch: 134
- objects in pack: 2,762
- `refs/remotes/origin/main`: `45fd21a6b41f67e2d25bffac1f8b7e236cc6555e`
- files in tree at origin/main: 379

No original source was altered. No source checkout, fetch, pull, reset, gc, repack, or merge was performed.

## 3. Duplicate conclusion

SRC-02 and SRC-06 bundle files have exactly the same SHA-256. Therefore they are byte-for-byte identical bundle artifacts. They are confirmed duplicate acquisitions of the same Git repository content at the time of acquisition—not merely likely duplicates based on matching refs.

Preserve both origin records, but deduplicate the payload to one verified bundle in the ARE vault.

## 4. Correction to F1.19/F1.20 probe behavior

The initial bundle-verification command emitted `error: need a repository to verify a bundle` because `git bundle verify` was invoked without a repository context. This was a command-context error, not evidence of a corrupt bundle. Verification was rerun successfully in a scratch bare repository, then a scratch mirror clone and full object fsck were performed.

The earlier F1.19 probe log included a connectivity-check message about needing a repository to verify a bundle; do not treat that message as proof of object-store damage. The standalone bundle verification is the authoritative verification evidence for this step.

## 5. ARE decision

Status of both sources:

- `BUNDLE_ACQUIRED`
- `SHA256_VERIFIED`
- `GIT_BUNDLE_VERIFY_PASS`
- `SCRATCH_MIRROR_CREATED`
- `GIT_FSCK_FULL_PASS`
- `DUPLICATE_PAYLOAD_CONFIRMED`

Next phase: inspect the verified scratch mirror, build a repository-level inventory and thematic index, then compare it against the already acquired canonical/backup source roots. No recovery, promotion, merge, or deployment decision is made in this report.