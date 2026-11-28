# ARE V4.9 — Preserved UI source checkpoint

The complete ARE V4.9 cockpit source snapshot is retained under [are/ui/v4/](../ui/v4/):
- `index.html`
- `app.js`
- `styles.css`

Source provenance: backup branch `backup/are-v49-preventive-20261128`, commit
`1813caff9545d32b677d46893bf28aaefcf90458`. The source files were SHA-256
compared against the local files at transfer time.

## Important implementation boundary

This is a preserved UI source snapshot, not a claim that all V4.9 genealogy
features are implemented or verified. The cockpit code itself marks its
repository, branch, commit and genealogy records as demo/sample data. Do not
present these records as live Git evidence. Real Git snapshot ingestion,
ref-to-SHA and tag-to-object mapping, DAG/reachability validation, merge edges,
and graph behavior remain separate implementation and verification work.

This integration deliberately keeps the original ARE V4.9 backup branch intact.
No local repository operation or production deployment is implied.
