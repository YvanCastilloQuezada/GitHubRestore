import json
import tempfile
import unittest
from pathlib import Path

from are.intelligence.mo12i.ingest import detect_report


def valid_graph():
    return {
        "schema": "ARE_CAPABILITY_EVIDENCE_GRAPH_0.1.1",
        "tool_version": "0.1.1",
        "generated_at": "2026-11-30T15:39:21Z",
        "summary": {
            "reports_processed": 0,
            "nodes": 0,
            "edges": 0,
            "issues": 0,
            "node_types": {}
        },
        "reports": [],
        "nodes": [],
        "edges": [],
        "issues": [],
        "limitations": []
    }


class SchemaDetectionTests(unittest.TestCase):
    def write_json(self, payload):
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        )
        json.dump(payload, tmp)
        tmp.close()
        return Path(tmp.name)

    def test_mo12g_detected_by_structure_not_filename(self):
        p = self.write_json(valid_graph())
        try:
            result = detect_report(p, valid_graph())
            self.assertEqual(result["report_type"], "capability_evidence_graph")
            self.assertEqual(result["detection_status"], "DETECTED")
            self.assertEqual(result["detection_basis"], "structural_schema_signature")
            self.assertEqual(result["schema_validation_errors"], [])
        finally:
            p.unlink(missing_ok=True)

    def test_mo12g_summary_mismatch_is_invalid(self):
        payload = valid_graph()
        payload["summary"]["nodes"] = 99
        p = self.write_json(payload)
        try:
            result = detect_report(p, payload)
            self.assertEqual(result["report_type"], "capability_evidence_graph")
            self.assertEqual(result["detection_status"], "INVALID")
            self.assertIn(
                "summary_count_mismatch:nodes",
                result["schema_validation_errors"]
            )
        finally:
            p.unlink(missing_ok=True)

    def test_unknown_json_remains_ambiguous(self):
        payload = {"arbitrary": "data"}
        p = self.write_json(payload)
        try:
            result = detect_report(p, payload)
            self.assertEqual(result["report_type"], "unknown")
            self.assertEqual(result["detection_status"], "AMBIGUOUS")
        finally:
            p.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
