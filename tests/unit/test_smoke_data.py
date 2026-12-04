"""Check every bundled smoke order against its expected result."""

from functools import partial

import pytest

from src.audit.clean import audit_orders, summarize_revenue
from src.audit.csv_io import load_orders_csv
from src.audit.stats import revenue_distribution
from src.checkout import solve_batch, solve_order
from src.checkout_io import read_orders_json
from src.config import ROOT, load_config

SMOKE = ROOT / "data" / "smoke"


@pytest.mark.parametrize(
    ("name", "is_v2", "expected"),
    [
        ("v1.json", False, [
            ("V1-ZERO", 0, 0, 0), ("V1-THRESHOLD", 0, 30000, 610000),
            ("V1-ROUND", 69600, 30000, 540401), ("V1-BELOW-CAP", 109999, 30000, 836667),
            ("V1-CAP", 110000, 30000, 870000), ("V1-FREE", 110000, 0, 1060000),
            ("V1-BAD-BOOL",), ("V1-BAD-STRING",), ("V1-CAP",), ("V1-MAX", 110000, 0, 999890000),
        ]),
        ("v2.txt", True, [
            ("V2-INELIGIBLE", 0, 0, 1170000), ("V2-THRESHOLD", 0, 30000, 1030000),
            ("V2-ROUND", 69600, 0, 1100400), ("V2-CAP", 110000, 30000, 1089999),
            ("V2-BAD-RANGE",), ("V2-BAD-FLOAT",), ("V2-MISSING",), ("V2-EQUAL", 110000, 0, 1060000),
        ]),
    ],
)
def test_checkout_smoke(name: str, is_v2: bool, expected: list[tuple]) -> None:
    orders = read_orders_json((SMOKE / name).read_text(encoding="utf-8"))
    solve = partial(solve_order, use_eligible=is_v2, rules=load_config().checkout)
    results = solve_batch(orders, solve)
    assert len(results) == len(expected)
    for result, (order_id, *amounts) in zip(results, expected):
        if not amounts:
            assert result == {"id": order_id, "error": "INVALID_INPUT"}
        else:
            discount, shipping, total = amounts
            assert result == {
                "id": order_id, "automatic_discount": discount, "voucher_discount": 0,
                "shipping": shipping, "total": total,
            }


def test_audit_smoke_has_each_exclusion_and_keeps_valid_outliers() -> None:
    clean, excluded = audit_orders(load_orders_csv(SMOKE / "orders.csv"), load_config().audit)
    assert len(clean) == 6
    assert summarize_revenue(clean)["revenue_vnd"] == 1088800
    assert [(row.row, row.order_id, row.reason) for row in excluded] == [
        (8, "T06", "DUPLICATE"), (9, "T07", "STATUS"), (10, "T08", "MISSING_AMOUNT"),
        (11, "T09", "NEGATIVE_AMOUNT"), (12, "T10", "CURRENCY"),
    ]
    distribution = revenue_distribution(clean)
    assert distribution is not None
    assert [(order.order_id, order.revenue_vnd) for order in distribution.outliers] == [("T01", 0), ("T06", 900000)]
