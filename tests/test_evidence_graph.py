import unittest

from are.evidence_graph import audit_graph


def make_graph(count=48):
    nodes = []
    edges = []

    for index in range(count):
        entity_id = f"ENTITY-{index:03d}"
        projection_id = f"CAPNODE-{index:03d}"

        nodes.append({
            "id": entity_id,
            "node_type": "capability_candidate",
            "candidate_only": True,
            "source_report": f"report-{index}.json",
            "source_pointer": f"/candidates/{index}",
        })

        nodes.append({
            "id": projection_id,
            "node_type": "capability_candidate",
            "candidate_only": True,
            "source_entity_id": entity_id,
            "attributes": {
                "report_path": f"report-{index}.json",
                "json_pointer": f"/candidates/{index}",
            },
        })

        edges.append({
            "id": f"CAPLINK-{index:03d}",
            "source": projection_id,
            "target": entity_id,
            "relationship_type": "capability_candidate_of",
            "candidate_only": True,
        })

    return {"nodes": nodes, "edges": edges}


class TestEvidenceGraphAudit(unittest.TestCase):

    def test_reconciles_48_entities_48_projections_48_links(self):
        result = audit_graph(make_graph())

        self.assertEqual(result["audit_status"], "PASS_WITH_LIMITATIONS")
        self.assertEqual(result["production_readiness"], "NO_GREEN")

        metrics = result["metrics"]
        self.assertEqual(metrics["candidate_entity_nodes"], 48)
        self.assertEqual(metrics["projection_nodes"], 48)
        self.assertEqual(metrics["candidate_links"], 48)
        self.assertEqual(metrics["resolved_projections"], 48)
        self.assertEqual(metrics["entities_linked"], 48)
        self.assertEqual(metrics["projections_linked"], 48)
        self.assertEqual(metrics["invalid_candidate_links"], 0)
        self.assertEqual(metrics["missing_entity_provenance"], 0)
        self.assertEqual(metrics["missing_projection_provenance"], 0)

    def test_does_not_count_projections_as_extra_entities(self):
        result = audit_graph(make_graph())
        metrics = result["metrics"]

        self.assertEqual(metrics["candidate_entity_nodes"], 48)
        self.assertEqual(metrics["projection_nodes"], 48)
        self.assertNotEqual(
            metrics["candidate_entity_nodes"],
            metrics["candidate_entity_nodes"] + metrics["projection_nodes"],
        )

    def test_detects_projection_with_missing_source_entity(self):
        graph = make_graph(2)
        graph["nodes"][-1]["source_entity_id"] = "MISSING-ENTITY"

        result = audit_graph(graph)

        self.assertEqual(result["audit_status"], "FAIL")
        self.assertEqual(result["metrics"]["unresolved_projections"], 1)

    def test_detects_invalid_caplink_direction(self):
        graph = make_graph(2)
        graph["edges"][0]["source"], graph["edges"][0]["target"] = (
            graph["edges"][0]["target"],
            graph["edges"][0]["source"],
        )

        result = audit_graph(graph)

        self.assertEqual(result["audit_status"], "FAIL")
        self.assertEqual(result["metrics"]["invalid_candidate_links"], 1)

    def test_detects_dangling_edge(self):
        graph = make_graph(1)
        graph["edges"].append({
            "id": "EDGE-DANGLING",
            "source": "ENTITY-000",
            "target": "NOT-IN-GRAPH",
        })

        result = audit_graph(graph)

        self.assertEqual(result["audit_status"], "FAIL")
        self.assertEqual(result["metrics"]["dangling_edges"], 1)

    def test_detects_duplicate_node_ids(self):
        graph = make_graph(1)
        graph["nodes"].append(dict(graph["nodes"][0]))

        result = audit_graph(graph)

        self.assertEqual(result["audit_status"], "FAIL")
        self.assertEqual(result["metrics"]["duplicate_node_ids"], 1)

    def test_reports_missing_provenance_without_confusing_it_with_links(self):
        graph = make_graph(1)
        graph["nodes"][0].pop("source_report")

        result = audit_graph(graph)

        self.assertEqual(result["audit_status"], "PASS_WITH_LIMITATIONS")
        self.assertEqual(result["metrics"]["missing_entity_provenance"], 1)
        self.assertEqual(result["metrics"]["invalid_candidate_links"], 0)

    def test_does_not_modify_input_graph(self):
        graph = make_graph(2)
        original = repr(graph)

        audit_graph(graph)

        self.assertEqual(repr(graph), original)


    def test_reads_real_mo12g_nested_provenance_and_relation_field(self):
        graph = {
            "nodes": [
                {
                    "id": "ENTITY-REAL",
                    "node_type": "capability_candidate",
                    "source_report": "/reports/source.json",
                    "source_pointer": "$.repositories[0].capabilities[0]",
                },
                {
                    "id": "CAPNODE-REAL",
                    "node_type": "capability_candidate",
                    "attributes": {
                        "source_entity_id": "ENTITY-REAL",
                        "capability_attributes": {
                            "report_path": "/reports/source.json",
                            "json_pointer": "$.repositories[0].capabilities[0]",
                        },
                    },
                },
            ],
            "edges": [
                {
                    "id": "CAPLINK-REAL",
                    "source": "CAPNODE-REAL",
                    "target": "ENTITY-REAL",
                    "relation": "capability_candidate_of",
                }
            ],
        }

        result = audit_graph(graph)
        metrics = result["metrics"]

        self.assertEqual(result["audit_status"], "PASS_WITH_LIMITATIONS")
        self.assertEqual(metrics["candidate_entity_nodes"], 1)
        self.assertEqual(metrics["projection_nodes"], 1)
        self.assertEqual(metrics["candidate_links"], 1)
        self.assertEqual(metrics["resolved_projections"], 1)
        self.assertEqual(metrics["invalid_candidate_links"], 0)
        self.assertEqual(metrics["missing_entity_provenance"], 0)
        self.assertEqual(metrics["missing_projection_provenance"], 0)

    def test_resolved_projection_count_counts_projection_records(self):
        graph = make_graph(2)
        graph["nodes"][-1]["source_entity_id"] = "MISSING-ENTITY"

        result = audit_graph(graph)

        self.assertEqual(result["metrics"]["resolved_projections"], 1)
        self.assertEqual(result["metrics"]["unresolved_projections"], 1)


    def test_reads_real_mo12g_nested_provenance_and_relation_field(self):
        graph = {
            "nodes": [
                {
                    "id": "ENTITY-REAL",
                    "node_type": "capability_candidate",
                    "source_report": "/reports/source.json",
                    "source_pointer": "$.repositories[0].capabilities[0]",
                },
                {
                    "id": "CAPNODE-REAL",
                    "node_type": "capability_candidate",
                    "attributes": {
                        "source_entity_id": "ENTITY-REAL",
                        "capability_attributes": {
                            "report_path": "/reports/source.json",
                            "json_pointer": "$.repositories[0].capabilities[0]",
                        },
                    },
                },
            ],
            "edges": [
                {
                    "id": "CAPLINK-REAL",
                    "source": "CAPNODE-REAL",
                    "target": "ENTITY-REAL",
                    "relation": "capability_candidate_of",
                }
            ],
        }

        result = audit_graph(graph)
        metrics = result["metrics"]

        self.assertEqual(result["audit_status"], "PASS_WITH_LIMITATIONS")
        self.assertEqual(metrics["candidate_entity_nodes"], 1)
        self.assertEqual(metrics["projection_nodes"], 1)
        self.assertEqual(metrics["candidate_links"], 1)
        self.assertEqual(metrics["resolved_projections"], 1)
        self.assertEqual(metrics["invalid_candidate_links"], 0)
        self.assertEqual(metrics["missing_entity_provenance"], 0)
        self.assertEqual(metrics["missing_projection_provenance"], 0)



if __name__ == "__main__":
    unittest.main()
