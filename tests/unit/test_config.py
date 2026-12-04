"""Validate the YAML schema and check that changed settings reach the rules."""

from functools import partial

import pytest

from starter import (
    AUDIT_RULES, PAYMENT_RULES, AuditRules, PaymentRules, audit_orders, load_orders_csv,
    read_orders_json, solve_batch, solve_order, summarize_revenue,
)

from src.config import CONFIG_PATH, ROOT, parse_config

SMOKE = ROOT / "data" / "smoke"
DEFAULT_YAML = CONFIG_PATH.read_text(encoding="utf-8")


def test_shipped_config_matches_the_assignment() -> None:
    config = parse_config(DEFAULT_YAML)
    assert config.audit == AuditRules("COMPLETED", 24900)
    assert config.payment == PaymentRules(1000000000, 580000, 12, 110000, 1170000)
    assert (config.audit, config.payment) == (AUDIT_RULES, PAYMENT_RULES)


@pytest.mark.parametrize("value", ["110_000", '"110000"', "110000.0", "true", "null", "-1", "0x1a", "0123"])
def test_config_money_requires_plain_integer_notation(value: str) -> None:
    with pytest.raises(ValueError, match="checkout.discount_cap"):
        parse_config(DEFAULT_YAML.replace("discount_cap: 110000", f"discount_cap: {value}"))


@pytest.mark.parametrize(
    ("old", "new", "error"),
    [
        ("discount_cap: 110000", "discount_cap: 110000\n  discount_cap: 90000", "lặp khóa"),
        ("discount_cap: 110000", "discount_cpa: 110000", "khóa không hỗ trợ"),
        ("  discount_cap: 110000\n", "", "thiếu khóa"),
        ("discount_percent: 12", "discount_percent: 101", "từ 0 đến 100"),
        ("free_shipping_threshold: 1170000", "free_shipping_threshold: 1000000001", "checkout.max_amount"),
        ("    VND: 1", "    VND: 2", "VND phải bằng 1"),
        ("    USD: 24900", "    USD: 0", "USD phải lớn hơn 0"),
        ("    USD: 24900", "    USD: 24900\n    EUR: 1000", "khóa không hỗ trợ"),
        ("accepted_status: COMPLETED", "accepted_status: true", "audit.accepted_status"),
        ("checkout:", "checkout: [", "YAML sai cú pháp"),
    ],
)
def test_config_reports_bad_keys_and_inconsistent_values(old: str, new: str, error: str) -> None:
    with pytest.raises(ValueError, match=error):
        parse_config(DEFAULT_YAML.replace(old, new))


def test_changed_audit_rate_and_status_change_only_expected_orders() -> None:
    source = load_orders_csv(SMOKE / "orders.csv")
    before, removed_before = audit_orders(source, parse_config(DEFAULT_YAML).audit)
    rate_yaml = DEFAULT_YAML.replace("USD: 24900", "USD: 25000")
    after, removed_after = audit_orders(source, parse_config(rate_yaml).audit)
    assert removed_before == removed_after
    assert summarize_revenue(before)["revenue_vnd"] == 1088800
    assert summarize_revenue(after)["revenue_vnd"] == 1089000
    assert [(old.order_id, new.revenue_vnd - old.revenue_vnd) for old, new in zip(before, after) if old != new] == [
        ("T03", 200),
    ]

    pending = parse_config(rate_yaml.replace("accepted_status: COMPLETED", "accepted_status: PENDING"))
    pending_clean, _ = audit_orders(source, pending.audit)
    assert [order.order_id for order in pending_clean] == ["T07"]


@pytest.mark.parametrize(
    ("name", "use_eligible", "focus_index", "expected_before", "expected_after"),
    [
        ("v1.json", False, 5, (110000, 0, 1060000), (90000, 30000, 1110000)),
        ("v2.txt", True, 2, (69600, 0, 1100400), (69600, 30000, 1130400)),
        ("v2.txt", True, 3, (110000, 30000, 1089999), (90000, 30000, 1109999)),
    ],
)
def test_changed_payment_config_applies_to_correct_base_and_shipping(
    check_case, name: str, use_eligible: bool, focus_index: int,
    expected_before: tuple[int, int, int], expected_after: tuple[int, int, int],
) -> None:
    orders = read_orders_json((SMOKE / name).read_text(encoding="utf-8"))
    baseline = parse_config(DEFAULT_YAML).payment
    candidate = parse_config(DEFAULT_YAML.replace("110000", "90000").replace("1170000", "1200000")).payment
    before = solve_batch(orders, partial(solve_order, use_eligible=use_eligible, rules=baseline))
    after = solve_batch(orders, partial(solve_order, use_eligible=use_eligible, rules=candidate))
    columns = ("automatic_discount", "shipping", "total")
    comparison = tuple(before[focus_index][key] for key in columns), tuple(after[focus_index][key] for key in columns)
    check_case("EDA/Streamlit | Giảm, phí và tổng trước/sau khi đổi YAML",
               orders[focus_index], (expected_before, expected_after), comparison)
    assert [row for row in before if "error" in row] == [row for row in after if "error" in row]


def test_changed_discount_threshold_percent_and_maximum() -> None:
    candidate = parse_config(
        DEFAULT_YAML.replace("discount_threshold: 580000", "discount_threshold: 600000")
        .replace("discount_percent: 12", "discount_percent: 10")
        .replace("max_amount: 1000000000", "max_amount: 2000000")
    ).payment

    solve = partial(solve_order, use_eligible=False, rules=candidate)
    assert solve({"id": "threshold", "subtotal": 600000, "shipping": 0})["automatic_discount"] == 0
    assert solve({"id": "percent", "subtotal": 600001, "shipping": 0})["automatic_discount"] == 60000
    assert solve({"id": "maximum", "subtotal": 0, "shipping": 2000001}) == {
        "id": "maximum", "error": "INVALID_INPUT",
    }
