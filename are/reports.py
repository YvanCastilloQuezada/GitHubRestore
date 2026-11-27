import json
from pathlib import Path


def save_json(data, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def save_markdown(data, path):
    path.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        "# ARE-01 — Source Inventory",
        "",
        f"- Scan time (UTC): `{data['generated_at_utc']}`",
        f"- Mode: **{data['mode']}**",
        f"- Repositories discovered: **{data['repository_count']}**",
        f"- Inventory SHA-256: `{data['inventory_fingerprint_sha256']}`",
        "",
        "## Summary",
        "",
        "| Repository | Default branch | Branch refs | Worktrees | Local changes | Stashes | Status |",
        "|---|---|---:|---:|---:|---:|---|",
    ]

    for r in data["repositories"]:
        if r.get("scan_status") != "ok":
            lines.append(
                f"| {r['name']} | — | — | — | — | — | ERROR |"
            )
            continue

        lines.append(
            f"| {r['name']} | {r.get('default_branch') or 'unknown'} "
            f"| {len(r['branches'])} | {len(r['worktrees'])} "
            f"| {len(r['status']['changes'])} | {len(r['stashes'])} | OK |"
        )

    lines.extend(["", "## Details", ""])

    for r in data["repositories"]:
        lines.extend([
            f"### {r['name']}",
            "",
            f"- Path: `{r['path']}`",
            f"- Scan status: **{r['scan_status']}**",
        ])

        if r["scan_status"] != "ok":
            lines.extend([f"- Error: `{r.get('error')}`", ""])
            continue

        lines.extend([
            f"- Default branch: `{r.get('default_branch') or 'unknown'}`",
            f"- Repository fingerprint: `{r['repository_fingerprint_sha256']}`",
            "",
            "#### Branches",
            "",
            "| Branch/ref | Kind | Commit date | SHA | Subject |",
            "|---|---|---|---|---|",
        ])

        for b in r["branches"]:
            subject = b["subject"].replace("|", "/")
            lines.append(
                f"| `{b['ref']}` | {b['kind']} | {b['commit_date']} "
                f"| `{b['sha'][:12]}` | {subject} |"
            )

        lines.extend(["", "#### Worktrees", ""])
        for w in r["worktrees"]:
            lines.append(
                f"- `{w.get('path')}` | branch: `{w.get('branch', 'unknown')}` "
                f"| HEAD: `{w.get('head', '')}`"
            )

        lines.extend(["", "#### Working-tree changes", ""])
        if not r["status"]["changes"]:
            lines.append("- Clean.")
        else:
            for c in r["status"]["changes"]:
                lines.append(
                    f"- `{c['index_status']}{c['worktree_status']}` "
                    f"`{c['path']}`"
                )

        lines.extend(["", "#### Remotes", ""])
        if not r["remotes"]:
            lines.append("- No remotes detected.")
        for remote in r["remotes"]:
            lines.append(
                f"- `{remote['name']}` — `{remote['url']}` "
                f"({', '.join(remote['directions'])})"
            )

        lines.extend(["", "#### Stashes", ""])
        if not r["stashes"]:
            lines.append("- None.")
        for stash in r["stashes"]:
            lines.append(
                f"- `{stash['selector']}` `{stash['sha'][:12]}` "
                f"{stash['date']} — {stash['subject']}"
            )

        lines.extend(["", "#### Recent commits (all refs)", ""])
        for c in r["recent_commits_all_refs"]:
            lines.append(
                f"- `{c['sha'][:12]}` · {c['date']} · {c['author']} · {c['subject']}"
            )

        lines.append("")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
