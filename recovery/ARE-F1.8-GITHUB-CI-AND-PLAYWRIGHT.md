# ARE F1.8 — GitHub Continuous Validation

## Objective
Make GitHub a repeatable test runner for ARE UI code, while keeping the recovery work read-only with respect to the original repositories and server copies.

## Pipeline
1. Node 24 checks JavaScript syntax.
2. Static structural assertions check required controls and lineage features.
3. Playwright is installed in the ephemeral GitHub runner.
4. Chromium is installed.
5. A browser smoke test opens the V4 UI from the checked-out workspace, checks the 10 thematic cards, imports a synthetic CSV, runs source comparison, and verifies a divergence is rendered in the lineage panel.

## Synthetic dataset
The smoke test uses three synthetic source records for one normalized path:
- SRC-01 with hash aaaa
- SRC-02 with hash bbbb
- SRC-03 with hash aaaa
The expected outcome is one path divergence across sources and a shared hash group. This validates the basic pipeline using artificial data; it is not an audit of real project copies.

## Scope and limitations
- This is a smoke test, not a full E2E workflow.
- It does not test large CSVs, malformed CSV, review-state persistence, security against malicious CSV, or every UI interaction.
- The test uses file:// loading, not a production server deployment.
- CI is expected to execute on branch pushes and pull requests targeting main. A run is not confirmed until the Actions page provides its result.
- GitHub Actions availability, billing/limits, repository settings and permissions can prevent execution. If no run appears, investigate Actions settings and event configuration rather than treating that as a pass.
- Green is only evidence for the listed checks. No merge or destructive recovery action is automated.

## Reproducibility
Workflow file: .github/workflows/are-ui-validation.yml
Static checks: are/tests/validate-ui.mjs
Browser smoke test: are/tests/ui-smoke.mjs
