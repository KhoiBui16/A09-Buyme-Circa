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
    args = parser.parse_args()
    test_path = "tests" if args.suite == "all" else f"tests/{args.suite}"
    return subprocess.call(
        [sys.executable, "-m", "pytest", "-ra", "--durations=5", test_path],
        cwd=ROOT,
    )


if __name__ == "__main__":
    raise SystemExit(main())
