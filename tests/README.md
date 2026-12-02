# ARE automated tests

Run the complete test suite with pytest from the repository root:

    python3 -m pytest -q

Run unittest-based tests separately:

    python3 -m unittest discover -s tests -v

The two commands do not necessarily execute the same tests. Unittest discovery does not automatically execute pytest function-based tests.

The suite includes:
- Git inventory tests using temporary repositories.
- Evidence graph structural audit tests using controlled fixtures.
- CLI integration tests for graph-audit.

Tests must not modify real ARKI/SICL source repositories or historical evidence sources.

For a manual graph audit, provide a real graph path and a separate report output path:

    python3 -m are graph-audit --input /path/to/evidence-graph.json --output /path/to/audit-report.json
