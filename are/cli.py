import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from .scanner import scan
from .evidence_graph import audit_graph
from .reports import save_json, save_markdown
from .intelligence.mo12i.ingest import ingest_report
from .intelligence.mo12i.mo12g_adapter import normalize_graph
from .intelligence.mo12i.mo12g_lineage import enrich_lineage
from .intelligence.mo12i.util import dump_json, load_json, sha256_file
from .intelligence.unified_graph.cli import add_parser as add_unified_graph_parser, run as run_unified_graph
from .copilot.cli import add_parser as add_copilot_parser, run as run_copilot



def main(argv=None):
    parser = argparse.ArgumentParser(prog="are", description="ARKI Recovery Engine — local READ-ONLY Git inventory")
    subparsers = parser.add_subparsers(dest="command", required=True)
    add_copilot_parser(subparsers)
    scan_parser = subparsers.add_parser("scan", help="Discover and inventory local Git repositories and worktrees")
    scan_parser.add_argument("--roots", nargs="+", required=True, help="One or more directories to scan")
    scan_parser.add_argument("--output", default="reports", help="Output directory for reports")
    scan_parser.add_argument("--max-depth", type=int, default=5, help="Discovery depth below each root (default: 5)")

    graph_parser = subparsers.add_parser(
        "graph-audit",
        help="Run a read-only structural audit of an ARE evidence graph"
    )
    graph_parser.add_argument("--input", required=True, help="Input evidence graph JSON")
    graph_parser.add_argument("--output", required=True, help="Output audit report JSON")


    intelligence_parser = subparsers.add_parser(
        "intelligence",
        help="ARE Intelligence Engine: MO-12I report and graph processing"
    )
    intelligence_sub = intelligence_parser.add_subparsers(
        dest="intelligence_command", required=True
    )

    ingest_parser = intelligence_sub.add_parser(
        "ingest", help="Ingest reports and preserve source evidence"
    )
    ingest_parser.add_argument("reports", nargs="+")
    ingest_parser.add_argument("--out", required=True)

    normalize_parser = intelligence_sub.add_parser(
        "normalize-mo12g", help="Normalize a MO-12G evidence graph"
    )
    normalize_parser.add_argument("--input", required=True)
    normalize_parser.add_argument("--output", required=True)

    lineage_parser = intelligence_sub.add_parser(
        "enrich-lineage", help="Enrich MO-12G relationship lineage"
    )
    lineage_parser.add_argument("--input", required=True)
    lineage_parser.add_argument("--output", required=True)

    unified_graph_parser = add_unified_graph_parser(intelligence_sub)

    args = parser.parse_args(argv)

    if args.command == "copilot":
        return run_copilot(args)

    if args.command == "scan":
        if args.max_depth < 0:
            parser.error("--max-depth must be >= 0")
        inventory = scan(args.roots, args.max_depth)
        outdir = Path(args.output).expanduser().resolve()
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        json_file = outdir / f"are_inventory_{timestamp}.json"
        markdown_file = outdir / f"are_inventory_{timestamp}.md"
        save_json(inventory, json_file)
        save_markdown(inventory, markdown_file)
        failed = sum(1 for r in inventory["repositories"] if r.get("scan_status") not in ("ok", "partial"))
        print("\n========== ARE-01.1 SCAN COMPLETE ==========")
        print("MODE: READ_ONLY")
        print(f"Repository groups: {inventory['repository_count']}")
        print(f"Working trees: {inventory.get('working_tree_count', 0)}")
        print(f"Errors: {failed}")
        print("Coverage status:", inventory["coverage_status"])
        if inventory["coverage_status"] == "empty_no_repositories_found":
            print("WARNING: No repositories discovered; this is not evidence of complete coverage.")
        print(f"Remote freshness: {inventory['remote_freshness']}")
        print(f"JSON report: {json_file}")
        print(f"Markdown report: {markdown_file}")
        print(f"Fingerprint: {inventory['inventory_fingerprint_sha256']}")
        print("==========================================")
        return 0

    if args.command == "graph-audit":
        input_file = Path(args.input).expanduser().resolve()
        output_file = Path(args.output).expanduser().resolve()

        try:
            graph = json.loads(input_file.read_text(encoding="utf-8"))
            report = audit_graph(graph)
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
            parser.error(f"graph-audit failed: {exc}")

        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8"
        )

        metrics = report["metrics"]
        print("\n========== ARE EVIDENCE GRAPH AUDIT ==========")
        print(f"Status: {report['audit_status']}")
        print(f"Production readiness: {report['production_readiness']}")
        print(f"Nodes: {metrics['total_nodes']}")
        print(f"Edges: {metrics['total_edges']}")
        print(f"Candidate entities: {metrics['candidate_entity_nodes']}")
        print(f"Projections: {metrics['projection_nodes']}")
        print(f"Candidate links: {metrics['candidate_links']}")
        print(f"Unresolved projections: {metrics['unresolved_projections']}")
        print(f"Invalid candidate links: {metrics['invalid_candidate_links']}")
        print(f"Report: {output_file}")
        print("==============================================")

        return 2 if report["audit_status"] == "FAIL" else 0



    if args.command == "intelligence":
        try:
            if args.intelligence_command == "graph":
                return run_unified_graph(args)
            if args.intelligence_command == "ingest":
                results = [
                    ingest_report(Path(name).expanduser().resolve())
                    for name in args.reports
                ]
                output = Path(args.out).expanduser().resolve()
                dump_json(output, {
                    "pipeline": "ARE_INTELLIGENCE",
                    "component": "MO-12I",
                    "version": "0.1.1",
                    "ingested": results
                })
                print(json.dumps({
                    "component": "MO-12I",
                    "report_count": len(results),
                    "output": str(output),
                    "statuses": [
                        result.get("adapter_status", "not_reported")
                        for result in results
                    ]
                }, indent=2, ensure_ascii=False))
                return 0

            if args.intelligence_command == "normalize-mo12g":
                input_file = Path(args.input).expanduser().resolve()
                output_file = Path(args.output).expanduser().resolve()
                graph = load_json(input_file)
                normalized = normalize_graph(
                    graph,
                    graph_sha256=sha256_file(input_file)
                )
                dump_json(output_file, normalized)
                print(json.dumps({
                    "operation": "normalize-mo12g",
                    "output": str(output_file),
                    "summary": normalized.get("summary", {}),
                    "integrity_report": normalized.get("integrity_report", {})
                }, indent=2, ensure_ascii=False))
                return 0

            if args.intelligence_command == "enrich-lineage":
                input_file = Path(args.input).expanduser().resolve()
                output_file = Path(args.output).expanduser().resolve()
                adapter = load_json(input_file)
                lineage = enrich_lineage(adapter)
                dump_json(output_file, lineage)
                print(json.dumps({
                    "operation": "enrich-lineage",
                    "output": str(output_file),
                    "summary": lineage.get("summary", {}),
                    "policies": lineage.get("policies", {})
                }, indent=2, ensure_ascii=False))
                return 0

        except (OSError, UnicodeError, ValueError, KeyError, TypeError) as exc:
            parser.error(f"intelligence operation failed: {exc}")


if __name__ == "__main__":
    raise SystemExit(main())
