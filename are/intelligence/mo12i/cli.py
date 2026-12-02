from __future__ import annotations
import argparse, json
from pathlib import Path
from .ingest import ingest_report
from .util import dump_json

def main():
    parser = argparse.ArgumentParser(prog='are-mo12i', description='Evidence-first MO-12I MVP tools')
    sub = parser.add_subparsers(dest='cmd', required=True)
    ing = sub.add_parser('ingest', help='register and hash report inputs without speculative normalization')
    ing.add_argument('reports', nargs='+')
    ing.add_argument('--out', required=True)
    args = parser.parse_args()
    if args.cmd == 'ingest':
        results = [ingest_report(Path(name)) for name in args.reports]
        dump_json(Path(args.out), {'pipeline': 'MO-12I', 'version': '0.1.1', 'ingested': results})
        print(json.dumps({'reports': len(results), 'output': args.out,
                        'statuses': [r['adapter_status'] for r in results]}, indent=2))
if __name__ == '__main__':
    main()
