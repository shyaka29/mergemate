"""MergeMate command-line interface."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from mergemate.core import MergeError, format_report, reconcile, write_csv


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reconcile two CSV exports using a stable key column.")
    parser.add_argument("base", type=Path, help="Existing CSV to preserve")
    parser.add_argument("incoming", type=Path, help="New CSV to merge into the base")
    parser.add_argument("--key", required=True, help="Column that uniquely identifies each row")
    parser.add_argument("--output", "-o", required=True, type=Path, help="Destination CSV")
    parser.add_argument("--on-conflict", choices=("keep-existing", "prefer-incoming", "error"), default="keep-existing")
    parser.add_argument("--json-report", action="store_true", help="Print a machine-readable summary")
    args = parser.parse_args(argv)
    try:
        result = reconcile(args.base, args.incoming, args.key, args.on_conflict)
        if args.on_conflict == "error" and result.conflicts:
            print(format_report(result), file=sys.stderr, end="")
            print("No output was written because conflicts were found.", file=sys.stderr)
            return 1
        write_csv(args.output, result)
    except MergeError as exc:
        print(f"mergemate: {exc}", file=sys.stderr)
        return 2
    if args.json_report:
        print(json.dumps({**result.to_dict(), "output": str(args.output)}, indent=2, ensure_ascii=False))
    else:
        print(format_report(result), end="")
        print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

