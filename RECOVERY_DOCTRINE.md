# ARE — Recovery Doctrine

ARE is a **read-only** engine by default. This is not a limitation; it is the doctrine.

## Principles

1. **Preserve first, understand second, transplant third, prune last.**
2. **Evidence before action.**
3. **No source modification without explicit approval.**
4. **Every action leaves evidence.**
5. **Human in the loop.**

## Write authority is progressive

| Phase | Read | Propose | Write (with approval) | Delete |
|---|---|---|---|---|
| ARE-01 | ✅ | — | — | — |
| ARE-02 | ✅ | ✅ | — | — |
| ARE-03 | ✅ | ✅ | — | — |
| ARE-04 | ✅ | ✅ | — | — |
| ARE-05 | ✅ | ✅ | — | — |
| ARE-06 | ✅ | ✅ | ✅ | — |
| ARE-07 | ✅ | ✅ | ✅ | ✅ (with approval) |

## The rule

> ARE can read everything, analyze everything, and propose everything.
> But initially: it does not delete, does not overwrite, does not merge, does not transplant without approval, does not modify AGK, does not declare recovered without evidence.
