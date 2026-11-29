# ARKI Recovery Engine (ARE)


ARE is an independent, local-first recovery inventory tool. Version 0.1.1 operates in READ-ONLY mode: it reads local Git metadata and working-tree state, and writes only its report files to the chosen output directory. It does not fetch, pull, checkout, merge, rebase, stage, commit, or alter scanned source repositories.

## ARE-01.1 capabilities
- Discovers repositories within user-supplied roots with a configurable depth.
- Groups linked worktrees by Git common directory so a worktree set is not counted as multiple repositories.
- Enumerates local and remote-tracking branch refs using full ref names.
- Records working-tree status and hashes content of changed regular files/symlinks (up to 50 MiB per file).
- Redacts user/password and sensitive URL query values from remote URLs.
- Explicitly marks remote freshness as `unknown_local_refs_only`; no network refresh is performed.
- Labels commit history as a 40-entry sample, not exhaustive.
- Produces JSON and Markdown inventory reports.

## Limits and safety
- Hashing is limited to changed files and 50 MiB per file; skipped items are recorded. A working-tree fingerprint is not a full repository snapshot hash.
- Git refs are local-only; remote branches may be stale.
- PRs, remote-only branches, server-side metadata, and complete history are not discovered in 0.1.1.
- A root that is itself a Git repo is treated as an entry point; linked worktrees from that repo are included even if outside that root.
- `--max-depth` limits discovery when walking directory roots; it does not limit worktrees enumerated directly from a discovered repository.
- Reports are written to the output directory. Use an output path outside the source roots to avoid report files appearing in scan coverage.

## Usage
```bash
python3 -m are scan --roots /path/to/repositories --output /path/to/reports --max-depth 5
```

## Tests
```bash
python3 -m unittest discover -s tests -v
```

No third-party dependencies required.


## Local repository selection API (F1.23)

The UI still contains legacy demo data; do not treat it as repository evidence. A read-only local service is available to discover and load real repositories from explicitly configured roots:

```bash
python3 -m are.local_api --roots /path/to/repositories --ui are/ui/v4 --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765`. API endpoints:
- `GET /api/health`: service status.
- `GET /api/discover`: discover repositories under configured roots (or pass repeated `root` query parameters).
- `POST /api/load`: load metadata for a previously discovered repository path. Request body: `{"path":"/absolute/repo/path"}

Loaded metadata is local-only: refs, branch/tag names, HEAD, total commit count and a 100-commit sample. No fetch/pull, checkout, merge, or write to scanned repositories. Remote URLs are redacted. Remote freshness is explicitly unknown/local refs only. F1.23 does not yet connect the V4 panels to this API; that is the next UI integration gate.
