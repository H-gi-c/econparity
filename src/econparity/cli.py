"""Command line: econparity stata.csv r.csv python.csv"""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional

from .compare import compare
from .report import format_report
from .results import read_csv


def _parse_source(spec: str):
    # "label=path" sets the label; a bare path uses the file name.
    if "=" in spec:
        label, path = spec.split("=", 1)
        return read_csv(path, label=label)
    return read_csv(spec)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="econparity",
        description="Compare the same regression estimated in Stata, R and Python, "
        "and explain why the results differ.",
    )
    parser.add_argument(
        "sources", nargs="+",
        help="result CSV files, as PATH or LABEL=PATH; the first one is the reference",
    )
    parser.add_argument("--rtol", type=float, default=1e-6,
                        help="relative tolerance for a match (default 1e-6)")
    parser.add_argument("--atol", type=float, default=1e-10,
                        help="absolute tolerance for a match (default 1e-10)")
    args = parser.parse_args(argv)

    if len(args.sources) < 2:
        parser.error("give at least two result files")
    try:
        results = [_parse_source(s) for s in args.sources]
        comparisons = compare(results, rtol=args.rtol, atol=args.atol)
    except (OSError, ValueError) as err:
        print(f"econparity: {err}", file=sys.stderr)
        return 2

    print(format_report(comparisons))
    return 0 if all(c.all_match for c in comparisons) else 1


if __name__ == "__main__":
    sys.exit(main())
