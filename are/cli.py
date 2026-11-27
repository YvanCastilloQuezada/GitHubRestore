import argparse
from datetime import datetime, timezone
from pathlib import Path

from .scanner import scan
from .reports import save_json, save_markdown


def main():
    parser = argparse.ArgumentParser(
        prog="are",
        description="ARKI Recovery Engine — READ-ONLY Git inventory scanner",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)
    scan_parser = subparsers.add_parser(
        "scan",
        help="Discover and inventory local Git repositories",
    )

    scan_parser.add_argument(
        "--roots",
        nargs="+",
        required=True,
        help="One or more directories to scan",
    )
    scan_parser.add_argument(
        "--output",
        default="reports",
        help="Directory for reports (default: reports)",
    )
    scan_parser.add_argument(
        "--max-depth",
        type=int,
        default=5,
        help="Discovery depth (default: 5)",
    )

    args = parser.parse_args()

    if args.command == "scan":
        inventory = scan(args.roots, args.max_depth)
        outdir = Path(args.output).expanduser().resolve()
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

        json_file = outdir / f"are_inventory_{timestamp}.json"
        markdown_file = outdir / f"are_inventory_{timestamp}.md"

        save_json(inventory, json_file)
        save_markdown(inventory, markdown_file)

        failed = sum(
            1 for r in inventory["repositories"]
            if r.get("scan_status") != "ok"
        )

        print("")
        print("========== ARE-01 SCAN COMPLETE ==========")
        print("MODE: READ_ONLY")
        print(f"Repositories: {inventory['repository_count']}")
        print(f"Errors: {failed}")
        print(f"JSON report: {json_file}")
        print(f"Markdown report: {markdown_file}")
        print(f"Fingerprint: {inventory['inventory_fingerprint_sha256']}")
        print("=======================================")


if __name__ == "__main__":
    main()
