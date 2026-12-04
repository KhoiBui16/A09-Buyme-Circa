"""Shared validation and integer pricing rules for checkout v1/v2."""

import json
from collections.abc import Callable
from typing import Literal, TypedDict, TypeGuard

from src.config import CheckoutRules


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


def solve_order(order: object, *, use_eligible: bool, rules: CheckoutRules) -> OrderResult:
    """Validate one order and calculate its payment, in integer VND."""
    if not isinstance(order, dict):
        return invalid_order(None)

    order_id = order.get("id")
    subtotal = order.get("subtotal")
    shipping = order.get("shipping")
    if (
        not isinstance(order_id, str)
        or not is_valid_amount(subtotal, rules.max_amount)
        or not is_valid_amount(shipping, rules.max_amount)
    ):
        return invalid_order(order_id)

    discount_base = order.get("eligible") if use_eligible else subtotal
    if not is_valid_amount(discount_base, subtotal):
        return invalid_order(order_id)

    automatic_discount = 0
    if discount_base > rules.discount_threshold:
        automatic_discount = min(discount_base * rules.discount_percent // 100, rules.discount_cap)

    voucher_discount = 0
    charged_shipping = 0 if subtotal >= rules.free_shipping_threshold else shipping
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
