# ARE F1.12 — Safe source-content acquisition

## Purpose
Acquire source file bodies from the local server into a separate, bounded, hashed evidence bundle. This script is read-only with respect to source roots; it writes only the output bundle.

## Guardrails
- Does not follow symlinks.
- Skips .git, node_modules, build outputs, virtual environments and caches.
- Skips credential-like filenames and applies a heuristic secret scan to file content.
- Per-file cap: 2 MiB. Total bundle cap: 300 MiB. File cap: 25,000.
- Every acquired file gets SHA-256 and a path keyed by source ID + relative path.
- Manifest includes skipped/error records and the exact source-relative paths.
- The secret filter is heuristic and cannot guarantee sensitive content removal. Review the bundle before uploading/sharing it.

## Execution
Requires a user-run copy/paste command on the server. No local filesystem access is available to this agent; no scan is claimed until the script is executed and the bundle is provided.
