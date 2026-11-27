# ARKI Recovery Engine (ARE)

ARE-01: Read-only Git source scanner MVP.

Requirements:
- Python 3
- Git

First scanner:
- Discover local Git repositories
- Enumerate branches and branch SHAs
- Record remotes
- Record working-tree changes
- Record worktrees
- Record stashes
- Record recent commits
- Export JSON and Markdown

Safety:
- READ ONLY
- Does not checkout branches
- Does not fetch or pull
- Does not merge
- Does not write into scanned repositories
- Does not delete anything

Usage:
python3 -m are scan --roots /path/to/repositories --output reports
