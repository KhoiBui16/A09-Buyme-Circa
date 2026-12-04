"""Read and write checkout JSON and connect the CLI to business rules."""

import argparse
import json
import sys
from functools import partial
from pathlib import Path
from typing import NoReturn

from src.checkout import OrderResult, solve_batch, solve_order
from src.config import CONFIG_PATH, load_config


def reject_json_constant(value: str) -> NoReturn:
    """Reject the non-JSON tokens NaN and Infinity."""
    raise ValueError(f"Giá trị không thuộc chuẩn JSON: {value}")


def read_orders_json(document: str) -> list[object]:
    """Decode a standard JSON array and raise ValueError for other documents."""
    orders = json.loads(document.removeprefix("\ufeff"), parse_constant=reject_json_constant)
    if not isinstance(orders, list):
        raise ValueError("Đầu vào phải là một mảng JSON.")
    return orders


def format_results(results: list[OrderResult]) -> str:
    """Serialize the result array as portable JSON with integer money fields."""
    return json.dumps(results, indent=2, allow_nan=False)


def run_cli(*, use_eligible: bool, argv: list[str] | None = None) -> int:
    """Read orders from a UTF-8 file or stdin and apply the selected version."""
    version = "v2" if use_eligible else "v1"
    parser = argparse.ArgumentParser(description=f"Calculate checkout {version} in VND.")
    parser.add_argument("input", nargs="?", type=Path, help="JSON or TXT file. Omit to read stdin.")
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    args = parser.parse_args(argv)
    try:
        rules = load_config(args.config).checkout
    except (OSError, ValueError) as exc:
        parser.exit(2, f"INVALID_CONFIG: {exc}\n")
    try:
        document = (
            args.input.read_text(encoding="utf-8-sig")
            if args.input is not None
            else sys.stdin.buffer.read().decode("utf-8-sig")
        )
        orders = read_orders_json(document)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"INVALID_JSON_INPUT: {exc}\n")
    solve = partial(solve_order, use_eligible=use_eligible, rules=rules)
    print(format_results(solve_batch(orders, solve)))
    return 0
