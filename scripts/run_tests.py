"""Run just the unit tests, just the end-to-end tests, or the full A09 suite."""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    """Run pytest with the same interpreter used to launch this script."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", nargs="?", choices=("all", "unit", "e2e"), default="all")
    parser.add_argument("-k", metavar="EXPR", help="Run only cases matching the pytest expression.")
    parser.add_argument("--compact", action="store_true", help="Show the compact pytest progress display.")
    args = parser.parse_args()
    test_path = "tests" if args.suite == "all" else f"tests/{args.suite}"
    command = [sys.executable, "-X", "utf8", "-m", "pytest", "-ra", "--durations=5"]
    if not args.compact:
        command.extend(("-v", "--capture=tee-sys"))
    if args.k:
        command.extend(("-k", args.k))
    return subprocess.call(
        [*command, test_path],
        cwd=ROOT,
    )


if __name__ == "__main__":
    raise SystemExit(main())
