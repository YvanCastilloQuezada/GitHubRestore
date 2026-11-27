# Changelog

All notable changes to ARE will be documented in this file.
Format based on [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Planned (0.1.3)
- `--timeout-per-repo` and `--timeout-total` flags.
- `schemas/source_inventory.v1.json` with validation.
- `save_json` fix for `source_manifest`.
- Explicit "does not touch sources" test.

## [0.1.1] - 2026-11-27

### Added
- Initial read-only Git scanner.
- Inventory of branches, worktrees, stashes, remotes, working-tree status.
- Credential redaction in remote URLs.
- JSON + Markdown reports with SHA-256 fingerprint.
- 9 unit tests covering branch refs, pipes in subjects, dirty files, worktrees, credentials.

### Known limitations
- No `--timeout-per-repo` yet.
- No JSON schema validation yet.
- No GitHub API connector.
- No thematic classifier, comparison, transplant, or pruning.
