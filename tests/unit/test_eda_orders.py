"""CSV line numbers, rejection precedence, conversion and outlier calculation."""

from io import StringIO

import pytest

from src.audit.clean import CleanOrder, audit_orders, parse_amount, summarize_revenue
from src.audit.csv_io import read_orders_csv
from src.audit.stats import profile_orders, revenue_distribution
from src.config import AuditRules

HEADER = "order_id,customer_id,status,amount,currency\n"
RULES = AuditRules("COMPLETED", 24900)


def test_all_reasons_in_priority_order_and_zero_preserved() -> None:
    orders = read_orders_csv(StringIO(
        HEADER
        + "first,C1,PENDING,,GBP\n"
        + "first,C1,COMPLETED,800,VND\n"
        + "blank,C2,COMPLETED,,GBP\n"
        + "negative,C3,COMPLETED,-5,EUR\n"
        + "currency,C4,COMPLETED,0,EUR\n"
        + "zero,C5,COMPLETED,0,VND\n"
        + "usd,C6,COMPLETED,29,USD\n"
        + "decimal,C7,COMPLETED,2.5,VND\n"
    ))
    clean, excluded = audit_orders(orders, RULES)
    assert [(order.row, order.order_id, order.reason) for order in excluded] == [
        (2, "first", "STATUS"),
        (3, "first", "DUPLICATE"),
        (4, "blank", "MISSING_AMOUNT"),
        (5, "negative", "NEGATIVE_AMOUNT"),
        (6, "currency", "CURRENCY"),
        (9, "decimal", "MISSING_AMOUNT"),
    ]
    assert summarize_revenue(clean) == {
        "valid_orders": 2, "revenue_vnd": 722100, "revenue_by_customer": {"C5": 0, "C6": 722100},
    }
    profile = profile_orders(orders, clean, excluded, RULES)
    assert profile["raw_missing_amount_rows"] == [2, 4]
    assert profile["raw_non_integer_amount_rows"] == [9]


def test_physical_row_number_after_multiline_field() -> None:
    orders = read_orders_csv(StringIO(HEADER + 'A,"C\n1",COMPLETED,0,VND\nB,C2,COMPLETED,,VND\n'))
    clean, excluded = audit_orders(orders, RULES)
    assert clean[0].row == 2
    assert excluded[0].row == 4


@pytest.mark.parametrize("csv_text", ["", "wrong,header\n", HEADER + "A,C1,COMPLETED,50\n"])
def test_reject_wrong_csv_structure(csv_text: str) -> None:
    with pytest.raises(ValueError):
        read_orders_csv(StringIO(csv_text))


def test_empty_input_and_outliers() -> None:
    assert audit_orders(read_orders_csv(StringIO(HEADER)), RULES) == ([], [])
    assert summarize_revenue([]) == {"valid_orders": 0, "revenue_vnd": 0, "revenue_by_customer": {}}
    assert revenue_distribution([]) is None

    clean = [CleanOrder(row, str(row), "C1", revenue) for row, revenue in enumerate([0, 1, 1, 2, 100], start=2)]
    distribution = revenue_distribution(clean)
    assert distribution is not None
    assert distribution.median == 1
    assert distribution.outliers == [clean[-1]]


@pytest.mark.parametrize("amount", ["", "  ", "110_000", "110,000", "10.0", "1e2"])
def test_amount_rejects_non_integer_notation(amount: str) -> None:
    assert parse_amount(amount) is None
