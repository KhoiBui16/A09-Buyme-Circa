"""Check every bundled smoke order against its expected result."""

import pytest

from starter import (
    audit_orders, load_orders_csv, read_orders_json, solve, solve_batch, solve_v2, summarize_revenue,
)

from src.audit.stats import revenue_distribution
from src.config import ROOT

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
def test_payment_smoke(check_case, name: str, is_v2: bool, expected: list[tuple]) -> None:
    orders = read_orders_json((SMOKE / name).read_text(encoding="utf-8"))
    results = solve_batch(orders, solve_v2 if is_v2 else solve)
    assert len(results) == len(expected)
    exercise = "Bài 3" if is_v2 else "Bài 2"
    for order, result, (order_id, *amounts) in zip(orders, results, expected, strict=True):
        if not amounts:
            expected_row = {"id": order_id, "error": "INVALID_INPUT"}
        else:
            discount, shipping, total = amounts
            expected_row = {
                "id": order_id, "automatic_discount": discount, "voucher_discount": 0,
                "shipping": shipping, "total": total,
            }
        check_case(f"{exercise} | Dữ liệu mẫu mở rộng {name}", order, expected_row, result)


def test_audit_smoke_has_each_exclusion_and_keeps_valid_outliers(check_case) -> None:
    clean, excluded = audit_orders(load_orders_csv(SMOKE / "orders.csv"))
    check_case("Bài 1 | Số đơn giữ, số dòng loại và doanh thu của mẫu mở rộng",
               "data/smoke/orders.csv", (6, 5, 1088800),
               (len(clean), len(excluded), summarize_revenue(clean)["revenue_vnd"]))
    assert [(row.row, row.order_id, row.reason) for row in excluded] == [
        (8, "T06", "DUPLICATE"), (9, "T07", "STATUS"), (10, "T08", "MISSING_AMOUNT"),
        (11, "T09", "NEGATIVE_AMOUNT"), (12, "T10", "CURRENCY"),
    ]
    distribution = revenue_distribution(clean)
    assert distribution is not None
    assert [(order.order_id, order.revenue_vnd) for order in distribution.outliers] == [("T01", 0), ("T06", 900000)]
