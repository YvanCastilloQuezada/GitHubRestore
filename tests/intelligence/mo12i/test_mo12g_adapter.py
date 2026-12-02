import unittest

from are.intelligence.mo12i.mo12g_adapter import normalize_graph


def make_graph():
    nodes = [
        {
            "id": "repo-1",
            "type": "repository",
            "label": "repo",
            "attributes": {"report_path": "r1.json"},
        },
        {
            "id": "cap-1",
            "type": "capability_candidate",
            "label": "candidate",
            "attributes": {
                "report_path": "r1.json",
                "json_pointer": "$.capabilities[0]",
                "candidate_only": True,
            },
        },
        {
            "id": "file-1",
            "type": "file_reference",
            "label": "src/main.py",
            "attributes": {
                "report_path": "r1.json",
                "json_pointer": "$.evidence[0]",
            },
        },
    ]
    edges = [
        {
            "id": "edge-1",
            "source": "repo-1",
            "target": "cap-1",
            "relation": "has_candidate_capability",
            "attributes": {},
        },
        {
            "id": "edge-2",
            "source": "cap-1",
            "target": "file-1",
            "relation": "candidate_evidence_file",
            "attributes": {"report_path": "r1.json"},
        },
    ]
    return {
        "schema": "ARE_CAPABILITY_EVIDENCE_GRAPH_0.1.1",
        "tool_version": "0.1.1",
        "generated_at": "2026-11-30T00:00:00Z",
        "summary": {},
        "reports": [{"path": "r1.json", "sha256": "abc"}],
        "nodes": nodes,
        "edges": edges,
        "issues": [],
        "limitations": ["static evidence only"],
    }


class AdapterTests(unittest.TestCase):
    def test_normalizes_node_and_relationship_counts(self):
        result = normalize_graph(make_graph())
        self.assertEqual(result["summary"]["normalized_nodes"], 3)
        self.assertEqual(result["summary"]["normalized_relationships"], 2)

    def test_preserves_relation_field_semantics(self):
        result = normalize_graph(make_graph())
        types = {
            r["relationship_type"]
            for r in result["normalized_relationships"]
        }
        self.assertIn("has_candidate_capability", types)
        self.assertIn("candidate_evidence_file", types)

    def test_candidate_not_promoted_to_verified_capability(self):
        result = normalize_graph(make_graph())
        self.assertEqual(len(result["candidate_capability_registry"]), 1)
        candidate = result["candidate_capability_registry"][0]
        self.assertTrue(candidate["candidate_only"])

    def test_preserves_lineage(self):
        result = normalize_graph(make_graph())
        candidate = next(
            n for n in result["normalized_nodes"]
            if n["entity_id"] == "cap-1"
        )
        self.assertEqual(candidate["source_pointer"], "$.capabilities[0]")

    def test_detects_dangling_edge(self):
        graph = make_graph()
        graph["edges"][0]["target"] = "missing-node"
        result = normalize_graph(graph)
        self.assertFalse(result["integrity_report"]["structural_integrity_pass"])
        self.assertEqual(len(result["integrity_report"]["dangling_targets"]), 1)

    def test_rejects_wrong_schema(self):
        graph = make_graph()
        graph["schema"] = "UNKNOWN"
        with self.assertRaises(ValueError):
            normalize_graph(graph)

    def test_deterministic_hash(self):
        a = normalize_graph(make_graph())
        b = normalize_graph(make_graph())
        self.assertEqual(
            a["adapter_manifest"]["normalized_content_sha256"],
            b["adapter_manifest"]["normalized_content_sha256"],
        )


if __name__ == "__main__":
    unittest.main()
