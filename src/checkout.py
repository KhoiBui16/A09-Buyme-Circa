"""Shared validation, pricing rules and JSON entry points for checkout v1/v2."""

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Literal, NoReturn, TypedDict, TypeGuard

MAX_AMOUNT = 1_000_000_000
DISCOUNT_THRESHOLD = 580_000
DISCOUNT_PERCENT = 12
DISCOUNT_CAP = 110_000
FREE_SHIPPING_THRESHOLD = 1_170_000


class Payment(TypedDict):
    """Checkout result for a valid order."""

    id: str
    automatic_discount: int
    voucher_discount: int
    shipping: int
    total: int


class InvalidOrder(TypedDict):
    """Checkout result for an invalid order."""

    id: object
    error: Literal["INVALID_INPUT"]


OrderResult = Payment | InvalidOrder
OrderSolver = Callable[[object], OrderResult]


def is_valid_amount(value: object, maximum: int) -> TypeGuard[int]:
    """Check for a JSON integer in the inclusive range 0..maximum."""
    return type(value) is int and 0 <= value <= maximum


def invalid_order(order_id: object) -> InvalidOrder:
    """Echo an available JSON ID, using null if it cannot be encoded."""
    if order_id is not None and not isinstance(order_id, str):
        try:
            json.dumps(order_id, allow_nan=False)
        except (TypeError, ValueError):
            order_id = None
    return {"id": order_id, "error": "INVALID_INPUT"}


def solve_order(order: object, *, use_eligible: bool) -> OrderResult:
    """Validate one order and calculate its payment, in integer VND."""
    if not isinstance(order, dict):
        return invalid_order(None)

    order_id = order.get("id")
    subtotal = order.get("subtotal")
    shipping = order.get("shipping")
    if (
        not isinstance(order_id, str)
        or not is_valid_amount(subtotal, MAX_AMOUNT)
        or not is_valid_amount(shipping, MAX_AMOUNT)
    ):
        return invalid_order(order_id)

    discount_base = order.get("eligible") if use_eligible else subtotal
    if not is_valid_amount(discount_base, subtotal):
        return invalid_order(order_id)

    automatic_discount = 0
    if discount_base > DISCOUNT_THRESHOLD:
        automatic_discount = min(discount_base * DISCOUNT_PERCENT // 100, DISCOUNT_CAP)

    voucher_discount = 0
    charged_shipping = 0 if subtotal >= FREE_SHIPPING_THRESHOLD else shipping
    return {
        "id": order_id,
        "automatic_discount": automatic_discount,
        "voucher_discount": voucher_discount,
        "shipping": charged_shipping,
        "total": subtotal - automatic_discount - voucher_discount + charged_shipping,
    }


def solve_batch(orders: list[object], solve: OrderSolver) -> list[OrderResult]:
    """Process orders in input order and reject repeated string IDs after the first."""
    results: list[OrderResult] = []
    seen_ids: set[str] = set()
    for order in orders:
        order_id = order.get("id") if isinstance(order, dict) else None
        if isinstance(order_id, str):
            if order_id in seen_ids:
                results.append(invalid_order(order_id))
                continue
            seen_ids.add(order_id)
        results.append(solve(order))
    return results


def reject_json_constant(value: str) -> NoReturn:
    """Reject the non-JSON tokens NaN and ±Infinity accepted by Python by default."""
    raise ValueError(f"Giá trị không thuộc chuẩn JSON: {value}")


def read_orders_json(document: str) -> list[object]:
    """Decode one JSON array. Raise ValueError for a malformed or non-array document."""
    orders = json.loads(document.removeprefix("\ufeff"), parse_constant=reject_json_constant)
    if not isinstance(orders, list):
        raise ValueError("Đầu vào phải là một mảng JSON.")
    return orders


def format_results(results: list[OrderResult]) -> str:
    """Serialize the result array as portable JSON."""
    return json.dumps(results, indent=2, allow_nan=False)


def run_cli(solve: OrderSolver, version: str, argv: list[str] | None = None) -> int:
    """Read a UTF-8 file or stdin, print the result array and return an exit code."""
    parser = argparse.ArgumentParser(description=f"Calculate checkout {version} in VND.")
    parser.add_argument("input", nargs="?", type=Path, help="JSON file. Omit to read stdin.")
    args = parser.parse_args(argv)
    try:
        document = (
            args.input.read_text(encoding="utf-8-sig")
            if args.input is not None
            else sys.stdin.buffer.read().decode("utf-8-sig")
        )
        orders = read_orders_json(document)
    except (OSError, ValueError) as exc:
        print(f"INVALID_JSON_INPUT: {exc}", file=sys.stderr)
        return 2
    print(format_results(solve_batch(orders, solve)))
    return 0
