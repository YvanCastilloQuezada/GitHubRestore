# ARE V4.11.1 — CSV intake and review panel

## Implemented in branch
- CSV file selection for F1.6 candidate output.
- Client-side CSV parsing (quoted cells, escaped quotes, commas/newlines).
- Candidate rows displayed when selecting a thematic card.
- Columns: source ID, repo type, path, blob SHA, Git/source status and review status.
- Local review statuses: candidate, accepted, rejected, duplicate, conflict, pending.
- CSV export for the imported set including review decisions.
- Category cards show candidate counts after import.


## Safety and limits
- Data is kept only in current browser session memory; it is not persisted or sent to backend.
- No automatic classification changes or source repo modifications.
- The UI cannot validate source health; it displays the supplied CSV value.
- Hash absence is rendered as blank/dash. Hashes are not calculated by UI.
- Review choices are not durable; exporting CSV is the current way to retain them.
- No runtime/browser validation has yet been performed. This is code review by source inspection only.


## User workflow
1. Run the F1.6 extractor on server after its final review.
2. Open the report's `thematic-candidates.csv`.
3. In GitHubRestore v4.11 branch preview, choose **ARE Temas**.
4. Import CSV and select a category card.
5. Review candidates; change status as needed.
6. Export review CSV to preserve local review decisions.



## Clarificación UI V4.11.3
El botón de exportación se denomina **Exportar revisión CSV**: exporta todo el conjunto importado con sus estados de revisión, no solo la categoría actualmente abierta.
