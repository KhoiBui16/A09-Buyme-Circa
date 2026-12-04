"""Exact payment examples, validation rules and v1/v2 regression checks."""

import pytest

from starter import OrderSolver, read_orders_json, solve, solve_batch, solve_v2

MAX_AMOUNT = 1000000000


@pytest.mark.parametrize(
    ("rule", "subtotal", "discount", "shipping", "total"),
    [
        ("Chấp nhận subtotal bằng 0", 0, 0, 30000, 30000),
        ("Dưới 580000 không giảm", 579999, 0, 30000, 609999),
        ("Đúng 580000 không giảm", 580000, 0, 30000, 610000),
        ("Trên 580000 giảm 12% và làm tròn xuống", 580001, 69600, 30000, 540401),
        ("Ngay dưới trần giảm 110000", 916666, 109999, 30000, 836667),
        ("Chạm trần giảm 110000", 916667, 110000, 30000, 836667),
        ("Khoản giảm bị giới hạn ở 110000", 950000, 110000, 30000, 870000),
        ("Dưới 1170000 vẫn tính phí giao hàng", 1169999, 110000, 30000, 1089999),
        ("Đúng 1170000 được miễn phí giao hàng", 1170000, 110000, 0, 1060000),
        ("Chấp nhận subtotal tối đa 1000000000", MAX_AMOUNT, 110000, 0, 999890000),
    ],
    ids=["zero", "below-580000", "at-580000", "above-580001", "below-cap", "at-cap",
         "capped", "below-free-shipping", "free-shipping", "maximum"],
)
def test_v1_boundary(check_case, rule: str, subtotal: int, discount: int, shipping: int, total: int) -> None:
    order = {"id": "A", "subtotal": subtotal, "shipping": 30000}
    expected = {
        "id": "A", "automatic_discount": discount, "voucher_discount": 0, "shipping": shipping, "total": total,
    }
    check_case(f"Bài 2 | {rule}", order, expected, solve(order))


def test_v1_discounts_ignore_shipping_and_extra_fields(check_case) -> None:
    order = {"id": "A", "subtotal": 580000, "shipping": MAX_AMOUNT, "eligible": 0, "voucher": 999}
    expected = {
        "id": "A", "automatic_discount": 0, "voucher_discount": 0, "shipping": MAX_AMOUNT, "total": 1000580000,
    }
    check_case("Bài 2 | Giảm theo subtotal, voucher luôn bằng 0", order, expected, solve(order))


@pytest.mark.parametrize("solver", [solve, solve_v2], ids=["v1", "v2"])
@pytest.mark.parametrize("field", ["subtotal", "shipping"])
@pytest.mark.parametrize("invalid", [True, False, "0", None, 0.0, 0.5, -1, MAX_AMOUNT + 1, [], {}])
def test_reject_invalid_money(check_case, solver: OrderSolver, field: str, invalid: object) -> None:
    order = {"id": "BAD", "subtotal": 0, "shipping": 0, "eligible": 0, field: invalid}
    rule = "Bài 2" if solver is solve else "Bài 3"
    check_case(f"{rule} | {field} phải là số nguyên trong khoảng cho phép",
               order, {"id": "BAD", "error": "INVALID_INPUT"}, solver(order))


@pytest.mark.parametrize("field", ["id", "subtotal", "shipping"])
def test_v1_rejects_missing_required_fields(check_case, field: str) -> None:
    order = {"id": "A", "subtotal": 0, "shipping": 0}
    del order[field]
    check_case(f"Bài 2 | Thiếu trường {field}", order, {"id": order.get("id"), "error": "INVALID_INPUT"}, solve(order))


@pytest.mark.parametrize("invalid", [True, "0", None, 0.0, -1, 580002])
def test_v2_rejects_invalid_eligible(check_case, invalid: object) -> None:
    order = {"id": "BAD", "subtotal": 580001, "shipping": 0, "eligible": invalid}
    check_case("Bài 3 | eligible phải là số nguyên từ 0 đến subtotal",
               order, {"id": "BAD", "error": "INVALID_INPUT"}, solve_v2(order))


def test_v2_requires_eligible(check_case) -> None:
    order = {"id": "A", "subtotal": 0, "shipping": 0}
    check_case("Bài 3 | Thiếu eligible", order, {"id": "A", "error": "INVALID_INPUT"}, solve_v2(order))


@pytest.mark.parametrize(
    ("subtotal", "eligible", "discount", "shipping", "total"),
    [
        (900000, 0, 0, 30000, 930000),
        (1169999, 580000, 0, 30000, 1199999),
        (1170000, 580001, 69600, 0, 1100400),
        (1170000, 916666, 109999, 0, 1060001),
        (1170000, 916675, 110000, 0, 1060000),
    ],
)
def test_v2_eligible_and_subtotal_control_different_rules(
    check_case, subtotal: int, eligible: int, discount: int, shipping: int, total: int
) -> None:
    order = {"id": "A", "subtotal": subtotal, "shipping": 30000, "eligible": eligible}
    expected = {
        "id": "A", "automatic_discount": discount, "voucher_discount": 0, "shipping": shipping, "total": total,
    }
    check_case("Bài 3 | Giảm theo eligible, giao hàng và tổng theo subtotal", order, expected, solve_v2(order))


@pytest.mark.parametrize("shipping", [0, 30000, MAX_AMOUNT])
def test_equal_eligible_preserves_full_v1_response(check_case, shipping: int) -> None:
    subtotals = [0, 1, 579999, 580000, 580001, 916666, 916667, 950000, 1169999, 1170000, MAX_AMOUNT]
    orders = [
        {"id": str(index), "subtotal": subtotal, "eligible": subtotal, "shipping": shipping}
        for index, subtotal in enumerate(subtotals)
    ]
    for order, v1, v2 in zip(orders, solve_batch(orders, solve), solve_batch(orders, solve_v2), strict=True):
        check_case("Bài 3 | eligible = subtotal cho cùng kết quả với v1", order, v1, v2)


def test_batch_keeps_order_and_reports_bad_items(check_case) -> None:
    bad_first = {"id": "A", "subtotal": False, "shipping": 0}
    duplicate = {"id": "A", "subtotal": 0, "shipping": 0}
    bad_id = {"id": 7, "subtotal": 0, "shipping": 0}
    good = {"id": "C-ñ", "subtotal": 12, "shipping": 0}
    orders = [bad_first, duplicate, bad_id, None, good]
    expected = [
        {"id": "A", "error": "INVALID_INPUT"},
        {"id": "A", "error": "INVALID_INPUT"},
        {"id": 7, "error": "INVALID_INPUT"},
        {"id": None, "error": "INVALID_INPUT"},
        {"id": "C-ñ", "automatic_discount": 0, "voucher_discount": 0, "shipping": 0, "total": 12},
    ]
    check_case("Bài 2 | Giữ thứ tự và xử lý tiếp sau đơn lỗi", orders, expected, solve_batch(orders, solve))


@pytest.mark.parametrize("solver,exercise", [(solve, "Bài 2"), (solve_v2, "Bài 3")], ids=["v1", "v2"])
def test_payment_output_money_is_integer(check_case, solver: OrderSolver, exercise: str) -> None:
    order = {"id": "A", "subtotal": 1170000, "shipping": 30000, "eligible": 580001}
    fields = ("automatic_discount", "voucher_discount", "shipping", "total")
    result = solver(order)
    check_case(f"{exercise} | Các trường tiền trong đầu ra có kiểu int", order,
               dict.fromkeys(fields, "int"), {field: type(result[field]).__name__ for field in fields})


@pytest.mark.parametrize("invalid", ["{", "{}", "null", '[{"subtotal": NaN}]', '[{"subtotal":110_000}]'])
def test_json_document_requires_standard_array(invalid: str) -> None:
    with pytest.raises(ValueError):
        read_orders_json(invalid)


def test_empty_json_batch_and_utf8_bom() -> None:
    assert solve_batch(read_orders_json("\ufeff[]"), solve_v2) == []
