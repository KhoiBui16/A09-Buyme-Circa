"""Exact checkout examples, validation rules and v1/v2 regression checks."""

import pytest

from src import checkout_v2, starter
from src.checkout import MAX_AMOUNT, OrderSolver, read_orders_json, solve_batch


@pytest.mark.parametrize(
    ("subtotal", "discount", "shipping", "total"),
    [
        (0, 0, 30_000, 30_000),
        (579_999, 0, 30_000, 609_999),
        (580_000, 0, 30_000, 610_000),
        (580_001, 69_600, 30_000, 540_401),
        (916_666, 109_999, 30_000, 836_667),
        (916_667, 110_000, 30_000, 836_667),
        (950_000, 110_000, 30_000, 870_000),
        (1_169_999, 110_000, 30_000, 1_089_999),
        (1_170_000, 110_000, 0, 1_060_000),
        (MAX_AMOUNT, 110_000, 0, 999_890_000),
    ],
)
def test_v1_boundary(subtotal: int, discount: int, shipping: int, total: int) -> None:
    assert starter.solve({"id": "A", "subtotal": subtotal, "shipping": 30_000}) == {
        "id": "A", "automatic_discount": discount, "voucher_discount": 0, "shipping": shipping, "total": total,
    }


def test_v1_discounts_ignore_shipping_and_extra_fields() -> None:
    order = {"id": "A", "subtotal": 580_000, "shipping": MAX_AMOUNT, "eligible": 0, "voucher": 999}
    assert starter.solve(order) == {
        "id": "A", "automatic_discount": 0, "voucher_discount": 0, "shipping": MAX_AMOUNT, "total": 1_000_580_000,
    }


@pytest.mark.parametrize("solve", [starter.solve, checkout_v2.solve], ids=["v1", "v2"])
@pytest.mark.parametrize("field", ["subtotal", "shipping"])
@pytest.mark.parametrize("invalid", [True, False, "0", None, 0.0, 0.5, -1, MAX_AMOUNT + 1, [], {}])
def test_reject_invalid_money(solve: OrderSolver, field: str, invalid: object) -> None:
    order = {"id": "BAD", "subtotal": 0, "shipping": 0, "eligible": 0, field: invalid}
    assert solve(order) == {"id": "BAD", "error": "INVALID_INPUT"}


@pytest.mark.parametrize("field", ["id", "subtotal", "shipping"])
def test_v1_rejects_missing_required_fields(field: str) -> None:
    order = {"id": "A", "subtotal": 0, "shipping": 0}
    del order[field]
    assert starter.solve(order) == {"id": order.get("id"), "error": "INVALID_INPUT"}


@pytest.mark.parametrize("invalid", [True, "0", None, 0.0, -1, 580_002])
def test_v2_rejects_invalid_eligible(invalid: object) -> None:
    order = {"id": "BAD", "subtotal": 580_001, "shipping": 0, "eligible": invalid}
    assert checkout_v2.solve(order) == {"id": "BAD", "error": "INVALID_INPUT"}


def test_v2_requires_eligible() -> None:
    assert checkout_v2.solve({"id": "A", "subtotal": 0, "shipping": 0}) == {
        "id": "A", "error": "INVALID_INPUT",
    }


@pytest.mark.parametrize(
    ("subtotal", "eligible", "discount", "shipping", "total"),
    [
        (900_000, 0, 0, 30_000, 930_000),
        (1_169_999, 580_000, 0, 30_000, 1_199_999),
        (1_170_000, 580_001, 69_600, 0, 1_100_400),
        (1_170_000, 916_666, 109_999, 0, 1_060_001),
        (1_170_000, 916_675, 110_000, 0, 1_060_000),
    ],
)
def test_v2_eligible_and_subtotal_control_different_rules(
    subtotal: int, eligible: int, discount: int, shipping: int, total: int
) -> None:
    assert checkout_v2.solve({"id": "A", "subtotal": subtotal, "shipping": 30_000, "eligible": eligible}) == {
        "id": "A", "automatic_discount": discount, "voucher_discount": 0, "shipping": shipping, "total": total,
    }


@pytest.mark.parametrize("shipping", [0, 30_000, MAX_AMOUNT])
def test_equal_eligible_preserves_full_v1_response(shipping: int) -> None:
    subtotals = [0, 1, 579_999, 580_000, 580_001, 916_666, 916_667, 950_000, 1_169_999, 1_170_000, MAX_AMOUNT]
    orders = [
        {"id": str(index), "subtotal": subtotal, "eligible": subtotal, "shipping": shipping}
        for index, subtotal in enumerate(subtotals)
    ]
    assert solve_batch(orders, checkout_v2.solve) == solve_batch(orders, starter.solve)


def test_batch_keeps_order_and_reports_bad_items() -> None:
    bad_first = {"id": "A", "subtotal": False, "shipping": 0}
    duplicate = {"id": "A", "subtotal": 0, "shipping": 0}
    bad_id = {"id": 7, "subtotal": 0, "shipping": 0}
    good = {"id": "C-ñ", "subtotal": 12, "shipping": 0}
    assert solve_batch([bad_first, duplicate, bad_id, None, good], starter.solve) == [
        {"id": "A", "error": "INVALID_INPUT"},
        {"id": "A", "error": "INVALID_INPUT"},
        {"id": 7, "error": "INVALID_INPUT"},
        {"id": None, "error": "INVALID_INPUT"},
        {"id": "C-ñ", "automatic_discount": 0, "voucher_discount": 0, "shipping": 0, "total": 12},
    ]


@pytest.mark.parametrize("invalid", ["{", "{}", "null", '[{"subtotal": NaN}]'])
def test_json_document_requires_standard_array(invalid: str) -> None:
    with pytest.raises(ValueError):
        read_orders_json(invalid)


def test_empty_json_batch_and_utf8_bom() -> None:
    assert solve_batch(read_orders_json("\ufeff[]"), checkout_v2.solve) == []
