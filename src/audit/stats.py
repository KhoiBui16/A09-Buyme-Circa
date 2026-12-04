"""Describe raw orders, exclusions and the valid revenue distribution."""

from collections import Counter
from dataclasses import asdict, dataclass

import numpy as np

from src.audit.clean import (
    REASONS, SOURCE_COLUMNS, CleanOrder, CsvOrder, ExcludedOrder, parse_amount, summarize_revenue,
)
from src.config import AuditRules

IQR_MULTIPLIER = 1.5


@dataclass(frozen=True)
class Distribution:
    """VND summary statistics and 1.5-IQR outliers for accepted orders."""

    minimum: int
    q1: float
    median: float
    q3: float
    maximum: int
    mean: float
    lower_fence: float
    upper_fence: float
    outliers: list[CleanOrder]


def revenue_distribution(clean: list[CleanOrder]) -> Distribution | None:
    """Use NumPy quartiles to flag observations outside the 1.5-IQR fences."""
    if not clean:
        return None
    revenue = np.array([order.revenue_vnd for order in clean], dtype=float)
    q1, median, q3 = map(float, np.percentile(revenue, [25, 50, 75]))
    iqr = q3 - q1
    lower_fence = q1 - IQR_MULTIPLIER * iqr
    upper_fence = q3 + IQR_MULTIPLIER * iqr
    return Distribution(
        min(order.revenue_vnd for order in clean), q1, median, q3,
        max(order.revenue_vnd for order in clean), float(revenue.mean()),
        lower_fence, upper_fence,
        [order for order in clean if not lower_fence <= order.revenue_vnd <= upper_fence],
    )


def profile_orders(
    orders: list[CsvOrder], clean: list[CleanOrder], excluded: list[ExcludedOrder], rules: AuditRules
) -> dict[str, object]:
    """Describe source fields, anomaly groups and converted VND amounts."""
    columns = {}
    for column in SOURCE_COLUMNS:
        values = [getattr(order, column) for order in orders]
        columns[column] = {
            "blank": sum(not value.strip() for value in values),
            "distinct_non_blank": len({value for value in values if value.strip()}),
        }
    amounts = [(order, parse_amount(order.amount)) for order in orders]
    statuses = Counter(order.status for order in orders)
    currencies = Counter(order.currency for order in orders)
    totals_by_currency: Counter[str] = Counter()
    for order, amount in amounts:
        if amount is not None:
            totals_by_currency[order.currency] += amount
    reasons = Counter(order.reason for order in excluded)
    counts = Counter(order.order_id for order in orders)
    distribution = revenue_distribution(clean)
    return {
        "raw_rows": len(orders),
        "raw_columns": len(SOURCE_COLUMNS),
        "column_profile": columns,
        "raw_status": dict(sorted(statuses.items())),
        "raw_currency": dict(sorted(currencies.items())),
        "raw_amount_totals_by_currency": {
            currency: totals_by_currency[currency] for currency in sorted(currencies)
        },
        "repeated_order_ids": {key: count for key, count in sorted(counts.items()) if count > 1},
        "raw_zero_amount_rows": [order.row for order, amount in amounts if amount == 0],
        "raw_negative_amount_rows": [
            order.row for order, amount in amounts if amount is not None and amount < 0
        ],
        "raw_missing_amount_rows": [order.row for order, _ in amounts if not order.amount.strip()],
        "raw_non_integer_amount_rows": [
            order.row for order, amount in amounts if order.amount.strip() and amount is None
        ],
        "exclusions_by_reason": {reason: reasons[reason] for reason in REASONS},
        "exchange_rate_vnd": rules.exchange_rate_vnd,
        "revenue_summary": summarize_revenue(clean),
        "valid_revenue_distribution_vnd": asdict(distribution) if distribution else None,
    }
