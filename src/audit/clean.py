"""Bài 1 rules, row types and exact revenue aggregation."""

import re
from collections import Counter
from dataclasses import dataclass
from typing import Literal, TypedDict

from src.config import AuditRules

SOURCE_COLUMNS = ("order_id", "customer_id", "status", "amount", "currency")
CLEAN_COLUMNS = ("order_id", "customer_id", "revenue_vnd")
EXCLUDED_COLUMNS = ("row", "order_id", "reason")
REASONS = ("DUPLICATE", "STATUS", "MISSING_AMOUNT", "NEGATIVE_AMOUNT", "CURRENCY")
ExclusionReason = Literal["DUPLICATE", "STATUS", "MISSING_AMOUNT", "NEGATIVE_AMOUNT", "CURRENCY"]


@dataclass(frozen=True)
class CsvOrder:
    """Original CSV fields and the physical line where the record starts."""

    row: int
    order_id: str
    customer_id: str
    status: str
    amount: str
    currency: str


@dataclass(frozen=True)
class CleanOrder:
    """Accepted order with its source line and integer VND revenue."""

    row: int
    order_id: str
    customer_id: str
    revenue_vnd: int


@dataclass(frozen=True)
class ExcludedOrder:
    """Rejected record and its highest-priority reason."""

    row: int
    order_id: str
    reason: ExclusionReason


class RevenueSummary(TypedDict):
    """Exact JSON schema requested for the revenue summary."""

    valid_orders: int
    revenue_vnd: int
    revenue_by_customer: dict[str, int]


def parse_amount(text: str) -> int | None:
    """Parse a base-ten integer amount or return None for an unusable value."""
    text = text.strip()
    return int(text) if re.fullmatch(r"[+-]?[0-9]+", text) else None


def audit_orders(
    orders: list[CsvOrder], rules: AuditRules
) -> tuple[list[CleanOrder], list[ExcludedOrder]]:
    """Keep the first order ID and assign one rejection reason per excluded line."""
    clean: list[CleanOrder] = []
    excluded: list[ExcludedOrder] = []
    seen_ids: set[str] = set()
    rates = rules.exchange_rate_vnd
    for order in orders:
        reason: ExclusionReason
        if order.order_id in seen_ids:
            reason = "DUPLICATE"
        else:
            seen_ids.add(order.order_id)
            if order.status != rules.accepted_status:
                reason = "STATUS"
            else:
                amount = parse_amount(order.amount)
                if amount is None:
                    reason = "MISSING_AMOUNT"
                elif amount < 0:
                    reason = "NEGATIVE_AMOUNT"
                elif order.currency not in rates:
                    reason = "CURRENCY"
                else:
                    revenue = amount * rates[order.currency]
                    clean.append(CleanOrder(order.row, order.order_id, order.customer_id, revenue))
                    continue
        excluded.append(ExcludedOrder(order.row, order.order_id, reason))
    return clean, excluded


def summarize_revenue(clean: list[CleanOrder]) -> RevenueSummary:
    """Sum exact VND amounts for accepted orders and their customers."""
    by_customer: Counter[str] = Counter()
    for order in clean:
        by_customer[order.customer_id] += order.revenue_vnd
    return {
        "valid_orders": len(clean),
        "revenue_vnd": sum(by_customer.values()),
        "revenue_by_customer": dict(sorted(by_customer.items())),
    }
