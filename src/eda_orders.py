"""Bài 1. Audit the order CSV, export deliverables and profile the dataset."""

import argparse
import csv
import json
import re
from collections import Counter
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Literal, TextIO, TypedDict

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parents[1]
EXCHANGE_RATE_VND = {"VND": 1, "USD": 24_900}
SOURCE_COLUMNS = ("order_id", "customer_id", "status", "amount", "currency")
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
    """Accepted order with the source line and revenue converted to integer VND."""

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


def read_orders_csv(source: TextIO) -> list[CsvOrder]:
    """Parse the five input fields and preserve physical line numbers (header = 1)."""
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


def parse_amount(text: str) -> int | None:
    """Parse a base-10 integer amount. Return None for blank or non-integer text."""
    text = text.strip()
    return int(text) if re.fullmatch(r"[+-]?[0-9]+", text) else None


def audit_orders(orders: list[CsvOrder]) -> tuple[list[CleanOrder], list[ExcludedOrder]]:
    """Keep the first order ID and assign one rejection reason per excluded row."""
    clean: list[CleanOrder] = []
    excluded: list[ExcludedOrder] = []
    seen_ids: set[str] = set()
    for order in orders:
        reason: ExclusionReason
        if order.order_id in seen_ids:
            reason = "DUPLICATE"
        else:
            seen_ids.add(order.order_id)
            if order.status != "COMPLETED":
                reason = "STATUS"
            else:
                amount = parse_amount(order.amount)
                if amount is None:
                    reason = "MISSING_AMOUNT"
                elif amount < 0:
                    reason = "NEGATIVE_AMOUNT"
                elif order.currency not in EXCHANGE_RATE_VND:
                    reason = "CURRENCY"
                else:
                    revenue = amount * EXCHANGE_RATE_VND[order.currency]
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


def revenue_distribution(clean: list[CleanOrder]) -> Distribution | None:
    """Use NumPy quartiles to flag observations outside the 1.5-IQR fences."""
    if not clean:
        return None
    revenue = np.array([order.revenue_vnd for order in clean], dtype=float)
    q1, median, q3 = (float(value) for value in np.percentile(revenue, [25, 50, 75]))
    iqr = q3 - q1
    lower_fence, upper_fence = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return Distribution(
        min(order.revenue_vnd for order in clean), q1, median, q3,
        max(order.revenue_vnd for order in clean), float(revenue.mean()),
        lower_fence, upper_fence,
        [order for order in clean if not lower_fence <= order.revenue_vnd <= upper_fence],
    )


def profile_orders(
    orders: list[CsvOrder], clean: list[CleanOrder], excluded: list[ExcludedOrder]
) -> dict[str, object]:
    """Describe raw fields, distinct IDs, anomalies and accepted VND amounts."""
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
        "raw_negative_amount_rows": [order.row for order, amount in amounts if amount is not None and amount < 0],
        "raw_missing_amount_rows": [order.row for order, _ in amounts if not order.amount.strip()],
        "raw_non_integer_amount_rows": [order.row for order, amount in amounts if order.amount.strip() and amount is None],
        "exclusions_by_reason": {reason: reasons[reason] for reason in REASONS},
        "exchange_rate_vnd": EXCHANGE_RATE_VND,
        "revenue_summary": summarize_revenue(clean),
        "valid_revenue_distribution_vnd": asdict(distribution) if distribution else None,
    }


def make_eda_figure(
    orders: list[CsvOrder], clean: list[CleanOrder], excluded: list[ExcludedOrder]
) -> Figure:
    """Plot raw statuses, excluded reasons, the valid distribution and customer totals."""
    figure = Figure(figsize=(12.5, 7.6), layout="constrained", facecolor="#f5f8fb")
    figure.suptitle("EDA đơn hàng", x=0.04, ha="left", fontsize=22, weight="bold", color="#142c42")
    (status_ax, reason_ax), (distribution_ax, customer_ax) = figure.subplots(2, 2)
    for axis in figure.axes:
        axis.spines[["top", "right"]].set_visible(False)
        axis.set_axisbelow(True)
        axis.grid(axis="x", alpha=0.2)

    def plot_counts(axis: Axes, title: str, labels: list[str], values: list[int], color: str) -> None:
        """Draw and label one ordered horizontal count chart."""
        axis.set_title(title, loc="left", pad=10, weight="bold")
        bars = axis.barh(labels, values, color=color, height=0.65)
        axis.bar_label(bars, padding=4)
        axis.invert_yaxis()
        axis.set_xlim(0, max(values, default=0) * 1.18 + 1)
        axis.set_xlabel("Số dòng")

    statuses = Counter(order.status for order in orders)
    reasons = Counter(order.reason for order in excluded)
    plot_counts(status_ax, "Trạng thái trong CSV gốc", list(statuses), list(statuses.values()), "#247d8c")
    plot_counts(reason_ax, "Dòng bị loại theo lý do ưu tiên", list(REASONS), [reasons[r] for r in REASONS], "#b45339")

    distribution_ax.set_title("Phân bố doanh thu mỗi đơn hợp lệ", loc="left", pad=10, weight="bold")
    distribution_ax.set_yticks([])
    if clean:
        values = [order.revenue_vnd for order in clean]
        distribution_ax.boxplot(
            values, orientation="horizontal", widths=0.35, patch_artist=True,
            boxprops={"facecolor": "#a8d3c7"}, medianprops={"color": "#255949", "linewidth": 2},
            flierprops={"marker": "o", "markerfacecolor": "#b45339", "markeredgecolor": "#b45339"},
        )
        distribution_ax.scatter(values, np.full(len(values), 0.70), s=22, alpha=0.65, color="#247d8c")
        distribution_ax.set_yticks([])
    else:
        distribution_ax.text(0.5, 0.5, "0 đơn hợp lệ", transform=distribution_ax.transAxes, ha="center")

    customer_ax.set_title("Doanh thu theo khách hàng", loc="left", pad=10, weight="bold")
    by_customer = summarize_revenue(clean)["revenue_by_customer"]
    ranked = sorted(by_customer, key=by_customer.__getitem__, reverse=True)
    customer_ax.barh(ranked, [by_customer[customer] for customer in ranked], color="#247d8c", height=0.65)
    customer_ax.invert_yaxis()
    for axis in (distribution_ax, customer_ax):
        axis.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value / 1_000_000:g}"))
        axis.set_xlabel("Triệu VND")
    return figure


def write_outputs(output_dir: Path, clean: list[CleanOrder], excluded: list[ExcludedOrder]) -> None:
    """Write clean.csv, excluded.csv and summary.json to the selected directory."""
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "clean.csv").open("w", encoding="utf-8", newline="") as destination:
        writer = csv.writer(destination, lineterminator="\n")
        writer.writerow(("order_id", "customer_id", "revenue_vnd"))
        writer.writerows((order.order_id, order.customer_id, order.revenue_vnd) for order in clean)
    with (output_dir / "excluded.csv").open("w", encoding="utf-8", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=[field.name for field in fields(ExcludedOrder)], lineterminator="\n")
        writer.writeheader()
        writer.writerows(asdict(order) for order in excluded)
    summary = json.dumps(summarize_revenue(clean), ensure_ascii=False, indent=2)
    (output_dir / "summary.json").write_text(summary + "\n", encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    """Read the CSV, generate outputs and the EDA figure, and print the profile."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, default=ROOT / "data" / "orders.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs")
    parser.add_argument("--figure", type=Path, default=ROOT / "asserts" / "orders_eda.png")
    args = parser.parse_args(argv)

    try:
        with args.input.open(encoding="utf-8-sig", newline="") as source:
            orders = read_orders_csv(source)
        clean, excluded = audit_orders(orders)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"INVALID_CSV_INPUT: {exc}\n")

    write_outputs(args.output_dir, clean, excluded)
    args.figure.parent.mkdir(parents=True, exist_ok=True)
    make_eda_figure(orders, clean, excluded).savefig(args.figure, dpi=150)
    print(json.dumps(profile_orders(orders, clean, excluded), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
