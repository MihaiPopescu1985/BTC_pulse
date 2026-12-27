"""Command line for the data generation layer.

    python -m datagen              both phases, in order
    python -m datagen databases    bring the databases up to date
    python -m datagen datasets     publish the datasets
"""
from __future__ import annotations

import argparse
import sys
from typing import Sequence

from datagen import pipeline

PHASES = ("databases", "datasets")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the requested phases, and return the process exit status."""
    parser = argparse.ArgumentParser(
        prog="python -m datagen", description=__doc__.splitlines()[0]
    )
    parser.add_argument(
        "phase",
        nargs="?",
        choices=PHASES,
        help="only this phase; both, in order, when left out",
    )
    parser.add_argument("-q", "--quiet", action="store_true", help="no progress output")
    parser.add_argument(
        "--at-once", type=int, default=1, metavar="N",
        help="load N block files, or read N databases, at the same time (default: 1)",
    )
    arguments = parser.parse_args(argv)

    if arguments.at_once < 1:
        parser.error("--at-once must be 1 or more")

    verbose = not arguments.quiet
    if arguments.phase != "datasets":
        pipeline.update_databases(at_once=arguments.at_once, verbose=verbose)
    if arguments.phase != "databases":
        pipeline.publish_datasets(verbose=verbose)
    return 0


if __name__ == "__main__":
    sys.exit(main())
