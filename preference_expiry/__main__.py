"""Command-line entry point for the research artifact."""
import argparse
from pathlib import Path
import subprocess
import sys
import tarfile

from .paper_results import render_paper_results
from .replay import VERIFIERS, find_repository, reproduce


def main():
    parser = argparse.ArgumentParser(prog="python -m preference_expiry",
                                     description="Reproduce the preference-expiry paper from saved model outputs.")
    commands = parser.add_subparsers(dest="command", required=True)
    results = commands.add_parser("results", help="display the paper's main estimates and score the year-blind rule")
    results.add_argument("--reports", type=Path, metavar="DIRECTORY",
                         help="read a full replay's reports instead of the shipped results")
    run = commands.add_parser("reproduce", help="verify saved predictions and regenerate the reports on CPU")
    run.add_argument("--study", choices=("all", *VERIFIERS), default="all",
                     help="study to replay (default: all)")
    run.add_argument("--output", type=Path, metavar="DIRECTORY",
                     help="directory for raw inputs and regenerated reports (default: build/)")
    args = parser.parse_args()
    try:
        if args.command == "results":
            print(render_paper_results(find_repository(), reports=args.reports))
        else:
            reproduce(args.study, args.output)
    except (OSError, ValueError, tarfile.TarError, subprocess.CalledProcessError) as error:
        operation = "Results" if args.command == "results" else "Replay"
        print(f"{operation} failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
