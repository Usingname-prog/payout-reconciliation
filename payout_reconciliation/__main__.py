"""Reconcile processor payout batches against a ledger and bank statement."""

import argparse
import csv
import json
from pathlib import Path

from .demo import DEMO_AS_OF, generate
from .report import reconcile


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    demo = commands.add_parser("demo", help="Generate and reconcile synthetic exports.")
    demo.add_argument("--seed", type=int, default=42)
    demo.add_argument("--output", type=Path, default=Path("artifacts/demo"))
    run = commands.add_parser("run", help="Reconcile three local CSV exports.")
    run.add_argument("--input", type=Path, required=True)
    run.add_argument("--as-of", required=True)
    run.add_argument("--output", type=Path, default=Path("artifacts/run"))

    args = parser.parse_args()
    try:
        if args.mode == "demo":
            source = args.output / "inputs"
            generate(source, args.seed)
            result = reconcile(source, args.output / "report", DEMO_AS_OF)
        else:
            result = reconcile(args.input, args.output / "report", args.as_of)
    except (csv.Error, ValueError, OSError) as error:
        parser.exit(2, f"error: {error}\n")
    print(json.dumps(result["statuses"], sort_keys=True))


if __name__ == "__main__":
    main()
