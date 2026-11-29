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


## Server execution — user copy/paste

The source acquisition utility and roots file are hosted in the public ARE branch. When acquisition is ready, the user can run the following launcher to download them and scan local roots. This action is not performed remotely by the assistant.

```bash
#!/usr/bin/env bash
set -euo pipefail
BASE="https://raw.githubusercontent.com/YvanCastilloQuezada/GitHubRestore/are/v4.11-thematic-hub/are/acquisition"
WORK="$HOME/ARE-F1.12-ACQUISITION"
mkdir -p "$WORK"
curl -fL "$BASE/are-source-acquire.py" -o "$WORK/are-source-acquire.py"
curl -fL "$BASE/roots-example.json" -o "$WORK/roots.json"
python3 "$WORK/are-source-acquire.py" --roots "$WORK/roots.json" --out "$WORK/ARE-CONTENT-BUNDLE-$(date -u +%Y%m%dT%H%M%SZ)"
```

Important: review the generated bundle before sharing it. The secret scan is heuristic; sensitive content may evade it. The script does not edit the source trees.
