"""A09 standalone starter. Audit CSV orders or calculate v1/v2 payments."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from io import StringIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TYPE_CHECKING, Literal, NoReturn, TextIO, TypedDict, TypeGuard

if TYPE_CHECKING:
    from yaml.nodes import Node


# Rules and optional YAML overrides
YAML_STRING = "tag:yaml.org,2002:str"
YAML_INTEGER = "tag:yaml.org,2002:int"


@dataclass(frozen=True)
class AuditRules:
    """Status accepted for revenue and the USD-to-VND conversion rate."""

    accepted_status: str
    usd_to_vnd: int

    @property
    def exchange_rate_vnd(self) -> dict[str, int]:
        """Return the only two supported currency rates in VND."""
        return {"VND": 1, "USD": self.usd_to_vnd}


@dataclass(frozen=True)
class PaymentRules:
    """Discount, shipping and validation parameters shared by v1 and v2."""

    max_amount: int
    discount_threshold: int
    discount_percent: int
    discount_cap: int
    free_shipping_threshold: int


@dataclass(frozen=True)
class Config:
    """Runtime configuration for all three exercises."""

    audit: AuditRules
    payment: PaymentRules


DEFAULT_CONFIG = Config(
    audit=AuditRules(accepted_status="COMPLETED", usd_to_vnd=24900),
    payment=PaymentRules(
        max_amount=1000000000,
        discount_threshold=580000,
        discount_percent=12,
        discount_cap=110000,
        free_shipping_threshold=1170000,
    ),
)


def read_fields(node: Node | None, names: tuple[str, ...], location: str) -> dict[str, Node]:
    """Require exactly the expected mapping keys and detect duplicate keys."""
    from yaml.nodes import MappingNode, ScalarNode

    if not isinstance(node, MappingNode):
        raise ValueError(f"{location} phải là một nhóm khóa YAML.")
    values: dict[str, Node] = {}
    for key, value in node.value:
        if not isinstance(key, ScalarNode) or key.tag != YAML_STRING or key.value not in names:
            label = key.value if isinstance(key, ScalarNode) else "(khóa phức hợp)"
            raise ValueError(f"{location} có khóa không hỗ trợ: {label}.")
        if key.value in values:
            raise ValueError(f"{location} lặp khóa {key.value}.")
        values[key.value] = value
    missing = [name for name in names if name not in values]
    if missing:
        raise ValueError(f"{location} thiếu khóa: {', '.join(missing)}.")
    return values


def read_integer(node: Node, location: str) -> int:
    """Require an unquoted non-negative base-ten integer using only digits."""
    from yaml.nodes import ScalarNode

    if (
        not isinstance(node, ScalarNode)
        or node.tag != YAML_INTEGER
        or node.style is not None
        or not re.fullmatch(r"0|[1-9][0-9]*", node.value)
    ):
        raise ValueError(f"{location} cần số nguyên không âm, ví dụ 110000.")
    return int(node.value)


def parse_config(document: str) -> Config:
    """Validate YAML syntax, exact keys, integer notation and rule bounds."""
    try:
        import yaml
        from yaml.nodes import ScalarNode
    except ImportError as exc:
        raise ValueError("Đọc YAML cần PyYAML. Cài bằng python -m pip install PyYAML.") from exc
    try:
        root = yaml.compose(document, Loader=yaml.SafeLoader)
    except yaml.YAMLError as exc:
        raise ValueError(f"YAML sai cú pháp. {exc}") from exc

    groups = read_fields(root, ("audit", "checkout"), "config.yaml")
    audit = read_fields(groups["audit"], ("accepted_status", "exchange_rate_vnd"), "audit")
    status = audit["accepted_status"]
    if (
        not isinstance(status, ScalarNode) or status.tag != YAML_STRING
        or not status.value or status.value != status.value.strip()
    ):
        raise ValueError("audit.accepted_status cần chuỗi trạng thái có giá trị.")
    rates = read_fields(audit["exchange_rate_vnd"], ("VND", "USD"), "audit.exchange_rate_vnd")
    vnd = read_integer(rates["VND"], "audit.exchange_rate_vnd.VND")
    usd = read_integer(rates["USD"], "audit.exchange_rate_vnd.USD")
    if vnd != 1 or usd == 0:
        raise ValueError("Tỷ giá VND phải bằng 1 và tỷ giá USD phải lớn hơn 0.")

    checkout_fields = ("max_amount", "discount_threshold", "discount_percent", "discount_cap", "free_shipping_threshold")
    fields = read_fields(groups["checkout"], checkout_fields, "checkout")
    rules = PaymentRules(**{name: read_integer(node, f"checkout.{name}") for name, node in fields.items()})
    if rules.discount_percent > 100:
        raise ValueError("checkout.discount_percent phải từ 0 đến 100.")
    if max(rules.discount_threshold, rules.free_shipping_threshold) > rules.max_amount:
        raise ValueError("Ngưỡng giảm giá và miễn giao hàng phải nằm trong khoảng từ 0 đến checkout.max_amount.")
    return Config(AuditRules(status.value, usd), rules)


def load_config(path: Path | None = None) -> Config:
    """Use the assignment defaults or an explicitly selected UTF-8 YAML file."""
    return DEFAULT_CONFIG if path is None else parse_config(path.read_text(encoding="utf-8-sig"))


# Bài 2 and 3: payment and JSON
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


def solve_order(order: object, *, use_eligible: bool, rules: PaymentRules) -> OrderResult:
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


def solve(order: object, *, rules: PaymentRules = DEFAULT_CONFIG.payment) -> OrderResult:
    """Keep the original single-order entry point for v1."""
    return solve_order(order, use_eligible=False, rules=rules)


def solve_v2(order: object, *, rules: PaymentRules = DEFAULT_CONFIG.payment) -> OrderResult:
    """Calculate v2 for one order using the eligible amount for discounts."""
    return solve_order(order, use_eligible=True, rules=rules)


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
    """Reject the non-JSON tokens NaN and Infinity."""
    raise ValueError(f"Giá trị không thuộc chuẩn JSON: {value}")


def read_orders_json(document: str) -> list[object]:
    """Decode a standard JSON array and raise ValueError for other documents."""
    orders = json.loads(document.removeprefix("\ufeff"), parse_constant=reject_json_constant)
    if not isinstance(orders, list):
        raise ValueError("Đầu vào phải là một mảng JSON.")
    return orders


def format_results(results: list[OrderResult]) -> str:
    """Serialize the result array as portable JSON with integer money fields."""
    return json.dumps(results, indent=2, allow_nan=False)


# Bài 1: CSV audit and data export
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
    orders: list[CsvOrder], rules: AuditRules = DEFAULT_CONFIG.audit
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


def read_orders_csv(source: TextIO) -> list[CsvOrder]:
    """Read the five CSV fields and number each record from its original line."""
    reader = csv.reader(source, strict=True)
    header = next(reader, [])
    if len(header) != len(SOURCE_COLUMNS) or set(header) != set(SOURCE_COLUMNS):
        raise ValueError("CSV cần đúng 5 cột: " + ", ".join(SOURCE_COLUMNS))
    orders: list[CsvOrder] = []
    while True:
        row = reader.line_num + 1
        values = next(reader, None)
        if values is None:
            return orders
        if len(values) != len(header):
            raise ValueError(f"Dòng {row}: cần đúng {len(header)} cột.")
        orders.append(CsvOrder(row=row, **dict(zip(header, values))))


def load_orders_csv(path: Path) -> list[CsvOrder]:
    """Read a UTF-8 CSV file with or without a byte order mark."""
    with path.open(encoding="utf-8-sig", newline="") as source:
        return read_orders_csv(source)


def build_outputs(
    directory: Path, clean: list[CleanOrder], excluded: list[ExcludedOrder]
) -> dict[Path, bytes]:
    """Serialize the three required data files without changing the filesystem."""
    clean_csv = StringIO(newline="")
    writer = csv.writer(clean_csv, lineterminator="\n")
    writer.writerow(CLEAN_COLUMNS)
    writer.writerows((row.order_id, row.customer_id, row.revenue_vnd) for row in clean)

    excluded_csv = StringIO(newline="")
    writer = csv.writer(excluded_csv, lineterminator="\n")
    writer.writerow(EXCLUDED_COLUMNS)
    writer.writerows((row.row, row.order_id, row.reason) for row in excluded)

    summary = json.dumps(summarize_revenue(clean), ensure_ascii=False, indent=2) + "\n"
    return {
        directory / "clean.csv": clean_csv.getvalue().encode(),
        directory / "excluded.csv": excluded_csv.getvalue().encode(),
        directory / "summary.json": summary.encode(),
    }


def verify_destinations(
    destinations: list[Path], *, protected: tuple[Path, ...], overwrite: bool
) -> None:
    """Reject duplicate targets, sources, directories and unintended overwrites."""
    resolved = [path.resolve() for path in destinations]
    if len(set(resolved)) != len(resolved) or set(resolved).intersection(path.resolve() for path in protected):
        raise ValueError("Đường dẫn xuất phải khác nhau và khác tệp đầu vào, tệp cấu hình.")
    for path in destinations:
        if path.is_dir():
            raise ValueError(f"Đường dẫn xuất là thư mục: {path}.")
        if not overwrite and (path.exists() or path.is_symlink()):
            raise FileExistsError(f"{path} đã tồn tại. Chọn đường dẫn mới hoặc thêm --overwrite.")


def write_artifacts(files: dict[Path, bytes], *, overwrite: bool) -> None:
    """Write new files exclusively or stage replacements before overwriting."""
    for path in files:
        path.parent.mkdir(parents=True, exist_ok=True)
    if not overwrite:
        created: list[Path] = []
        try:
            for path, payload in files.items():
                with path.open("xb") as output:
                    created.append(path)
                    output.write(payload)
        except OSError:
            for path in created:
                path.unlink(missing_ok=True)
            raise
        return

    staged: dict[Path, Path] = {}
    try:
        for path, payload in files.items():
            with NamedTemporaryFile(dir=path.parent, delete=False) as output:
                staged[path] = Path(output.name)
                output.write(payload)
        for path, temporary in staged.items():
            temporary.replace(path)
    finally:
        for temporary in staged.values():
            temporary.unlink(missing_ok=True)


def run_audit_cli(parser: argparse.ArgumentParser, args: argparse.Namespace, rules: AuditRules) -> int:
    """Read the requested CSV and optionally write the three submission files."""
    try:
        orders = load_orders_csv(args.input)
        clean, excluded = audit_orders(orders, rules)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"INVALID_CSV_INPUT: {exc}\n")

    if not args.preview:
        files = build_outputs(args.output_dir or Path("outputs"), clean, excluded)
        protected = (args.input, args.config) if args.config is not None else (args.input,)
        try:
            verify_destinations(list(files), protected=protected, overwrite=args.overwrite)
            write_artifacts(files, overwrite=args.overwrite)
        except (OSError, ValueError) as exc:
            parser.exit(2, f"OUTPUT_ERROR: {exc}\n")
    print(json.dumps(summarize_revenue(clean), indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run v1 by default, --version v2 for Bài 3, or --audit for Bài 1."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="Payment JSON/TXT file or audit CSV. Payment defaults to stdin.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--version", choices=("v1", "v2"), default="v1", help="Payment version. Defaults to v1.")
    mode.add_argument("--audit", action="store_true", help="Audit an orders CSV for Bài 1.")
    parser.add_argument("--config", type=Path, help="Override the built-in assignment rules with a YAML file.")
    parser.add_argument("--output-dir", type=Path, help="Audit destination. Defaults to ./outputs.")
    write_mode = parser.add_mutually_exclusive_group()
    write_mode.add_argument("--preview", action="store_true", help="Print the audit summary without writing files.")
    write_mode.add_argument("--overwrite", action="store_true", help="Allow replacement of the three audit files.")
    args = parser.parse_args(argv)
    if args.audit and args.input is None:
        parser.error("--audit cần đường dẫn CSV.")
    if not args.audit and (args.output_dir is not None or args.preview or args.overwrite):
        parser.error("--output-dir, --preview và --overwrite chỉ dùng cùng --audit.")

    try:
        config = load_config(args.config)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"INVALID_CONFIG: {exc}\n")
    if args.audit:
        return run_audit_cli(parser, args, config.audit)

    try:
        document = (
            args.input.read_text(encoding="utf-8-sig")
            if args.input is not None
            else sys.stdin.buffer.read().decode("utf-8-sig")
        )
        orders = read_orders_json(document)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"INVALID_JSON_INPUT: {exc}\n")
    solver = solve_v2 if args.version == "v2" else solve
    results = solve_batch(orders, partial(solver, rules=config.payment))
    print(format_results(results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
