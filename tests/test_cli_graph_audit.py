import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "are", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )


def test_graph_audit_cli_generates_report(tmp_path):
    graph = {
        "nodes": [],
        "edges": [],
    }

    input_file = tmp_path / "graph.json"
    output_file = tmp_path / "reports" / "audit.json"

    input_file.write_text(json.dumps(graph), encoding="utf-8")

    result = run_cli(
        "graph-audit",
        "--input", str(input_file),
        "--output", str(output_file),
    )

    assert result.returncode == 0, result.stderr
    assert output_file.exists()

    report = json.loads(output_file.read_text(encoding="utf-8"))
    assert report["schema"] == "are.evidence_graph_audit.v1"
    assert report["audit_status"] == "PASS_WITH_LIMITATIONS"
    assert report["production_readiness"] == "NO_GREEN"
    assert report["read_only"] is True


def test_graph_audit_cli_returns_nonzero_on_structural_failure(tmp_path):
    graph = {
        "nodes": [
            {"id": "DUPLICATE"},
            {"id": "DUPLICATE"},
        ],
        "edges": [],
    }

    input_file = tmp_path / "invalid_graph.json"
    output_file = tmp_path / "audit.json"

    input_file.write_text(json.dumps(graph), encoding="utf-8")

    result = run_cli(
        "graph-audit",
        "--input", str(input_file),
        "--output", str(output_file),
    )

    assert result.returncode == 2
    assert output_file.exists()

    report = json.loads(output_file.read_text(encoding="utf-8"))
    assert report["audit_status"] == "FAIL"


def test_scan_command_remains_available():
    result = run_cli("--help")
    assert result.returncode == 0
    assert "scan" in result.stdout
    assert "graph-audit" in result.stdout
