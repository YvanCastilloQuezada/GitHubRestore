# ARE V4.9 — Preventive checkpoint

Status: PREVENTIVE BASELINE / SOURCE SNAPSHOT PENDING

Repository: YvanCastilloQuezada/GitHubRestore
Base branch: main
Base commit: cfc35176812321292a659ef10683d5d978b7c449
Checkpoint branch: backup/are-v49-preventive-20261128

## Purpose
Preserve an isolated recovery point before further Genealogy graph work. The default branch is not modified by this checkpoint.

## Scope
This checkpoint points to the exact current `main` commit. It does not yet contain a source snapshot of the ARE V4.9 cockpit because the uploaded local archive could not be transferred through the connected GitHub file actions in this operation.

## Required source snapshot to complete the checkpoint
- `index.html`
- `app.js`
- `styles.css`
- Optional: README documenting the local installation and port 9091.

## Safety
- No merge to `main`.
- No Git operations against local ARKI repositories.
- No production deployment.
- No claim that the local ARE V4.9 files are backed up until the three source files are committed here.

## Genealogy work to follow
The next change should be developed on a separate feature branch from this checkpoint, with tests for:
- DAG parent-child integrity using full commit SHAs.
- Ref-to-SHA and tag-to-object mappings.
- Branch reachability filters.
- Multiple-parent merge edges.
- Stable graph layout under filtering, zoom, and history-window changes.
- Inspector fields without fabricated `undefined` values.
