from __future__ import annotations

import argparse
import json
from pathlib import Path

from ..mo12i.util import dump_json
from .loader import load_graph
from .queries import query_graph
from .validator import validate_graph


def add_parser(parent):
    parser = parent.add_parser(
        "graph",
        help="Read, validate and query an ARE unified evidence graph",
    )
    sub = parser.add_subparsers(dest="graph_command", required=True)

    audit = sub.add_parser("audit", help="Validate unified graph structure")
    audit.add_argument("--input", required=True)
    audit.add_argument("--output")

    query = sub.add_parser("query", help="Query nodes and relationships")
    query.add_argument("--input", required=True)
    query.add_argument("--node-type")
    query.add_argument("--relation")
    query.add_argument("--text")
    query.add_argument("--limit", type=int, default=100)
    query.add_argument("--output")

    return parser


def run(args) -> int:
    graph, digest = load_graph(Path(args.input))

    if args.graph_command == "audit":
        report = validate_graph(graph)
        report["source"] = {
            "path": str(Path(args.input).expanduser().resolve()),
            "sha256": digest,
            "schema": graph.get("schema"),
            "generated_at": graph.get("generated_at"),
        }

        if args.output:
            dump_json(Path(args.output), report)

        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 1 if report["audit_status"] == "FAIL" else 0

    if args.graph_command == "query":
        if args.limit < 1:
            raise ValueError("--limit must be >= 1")

        result = query_graph(
            graph,
            node_type=args.node_type,
            relation=args.relation,
            text=args.text,
            limit=args.limit,
        )
        result["source_sha256"] = digest

        if args.output:
            dump_json(Path(args.output), result)

        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0

    raise ValueError("Unknown graph command")
