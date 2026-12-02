import unittest

from are.intelligence.mo12i.mo12g_lineage import enrich_lineage


def node(nid, sources=None):
    sources = sources or []
    attrs = {}
    if sources:
        attrs["report_path"] = sources[0] if len(sources) == 1 else None
        if len(sources) > 1:
            attrs["sources"] = sources
    return {
        "entity_id": nid,
        "entity_type": "test_node",
        "attributes": attrs,
        "source_report": sources[0] if len(sources) == 1 else None,
    }


def rel(rid, source, target, direct=None):
    attrs = {}
    if direct:
        attrs["report_path"] = direct[0] if len(direct) == 1 else None
        if len(direct) > 1:
            attrs["sources"] = direct
    return {
        "relationship_id": rid,
        "source_entity_id": source,
        "target_entity_id": target,
        "relationship_type": "test_relation",
        "attributes": attrs,
        "source_report": direct[0] if direct and len(direct) == 1 else None,
    }


def adapter(nodes, relationships):
    return {
        "schema": "ARE_MO12G_NORMALIZED_ADAPTER_0.1.0",
        "normalized_nodes": nodes,
        "normalized_relationships": relationships,
        "adapter_manifest": {},
    }


class LineageTests(unittest.TestCase):
    def test_direct_source(self):
        result = enrich_lineage(adapter(
            [node("a", ["R1"]), node("b", ["R1"])],
            [rel("e1", "a", "b", ["R1"])]
        ))
        self.assertEqual(result["relationships"][0]["lineage_status"], "DIRECT")

    def test_inferred_from_single_endpoint_source(self):
        result = enrich_lineage(adapter(
            [node("a", ["R1"]), node("b")],
            [rel("e1", "a", "b")]
        ))
        self.assertEqual(
            result["relationships"][0]["lineage_status"],
            "INFERRED_FROM_ENDPOINTS"
        )

    def test_multi_source(self):
        result = enrich_lineage(adapter(
            [node("a", ["R1"]), node("b", ["R2"])],
            [rel("e1", "a", "b")]
        ))
        self.assertEqual(result["relationships"][0]["lineage_status"], "MULTI_SOURCE")

    def test_unresolved(self):
        result = enrich_lineage(adapter(
            [node("a"), node("b")],
            [rel("e1", "a", "b")]
        ))
        self.assertEqual(result["relationships"][0]["lineage_status"], "UNRESOLVED")

    def test_direct_source_not_false_conflict_when_endpoint_sources_differ(self):
        result = enrich_lineage(adapter(
            [node("a", ["R1"]), node("b", ["R2"])],
            [rel("e1", "a", "b", ["R3"])]
        ))
        record = result["relationships"][0]
        self.assertEqual(record["lineage_status"], "DIRECT_WITH_ENDPOINT_CONTEXT")
        self.assertEqual(record["direct_sources"], ["R3"])
        self.assertEqual(record["endpoint_sources"], ["R1", "R2"])

    def test_multiple_direct_sources_preserved(self):
        result = enrich_lineage(adapter(
            [node("a"), node("b")],
            [rel("e1", "a", "b", ["R1", "R2"])]
        ))
        record = result["relationships"][0]
        self.assertEqual(record["lineage_status"], "DIRECT")
        self.assertEqual(record["direct_sources"], ["R1", "R2"])

    def test_missing_endpoint(self):
        result = enrich_lineage(adapter(
            [node("a", ["R1"])],
            [rel("e1", "a", "missing")]
        ))
        record = result["relationships"][0]
        self.assertEqual(record["lineage_status"], "MISSING_ENDPOINT")
        self.assertEqual(record["missing_endpoints"], ["target"])

    def test_duplicate_node_rejected(self):
        with self.assertRaises(ValueError):
            enrich_lineage(adapter(
                [node("a"), node("a")],
                [rel("e1", "a", "a")]
            ))

    def test_deterministic_relationship_order(self):
        result = enrich_lineage(adapter(
            [node("a"), node("b")],
            [rel("e2", "a", "b"), rel("e1", "a", "b")]
        ))
        ids = [r["relationship_id"] for r in result["relationships"]]
        self.assertEqual(ids, ["e1", "e2"])

    def test_wrong_schema_rejected(self):
        with self.assertRaises(ValueError):
            enrich_lineage({"schema": "wrong", "normalized_nodes": [], "normalized_relationships": []})


if __name__ == "__main__":
    unittest.main()
