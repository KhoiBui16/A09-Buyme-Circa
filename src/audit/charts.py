"""Readable Matplotlib charts for the audit report and Streamlit."""

from collections import Counter
from dataclasses import dataclass

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, MaxNLocator

from src.audit.clean import REASONS, CleanOrder, CsvOrder, ExcludedOrder, summarize_revenue
from src.audit.stats import IQR_MULTIPLIER, revenue_distribution

STATUS_LABELS = {
    "COMPLETED": "Hoàn tất", "PENDING": "Chờ xử lý", "CANCELLED": "Đã hủy", "REFUNDED": "Hoàn tiền",
}
REASON_LABELS = {
    "DUPLICATE": "Trùng mã đơn", "STATUS": "Trạng thái bị loại", "MISSING_AMOUNT": "Thiếu số tiền",
    "NEGATIVE_AMOUNT": "Số tiền âm", "CURRENCY": "Tiền tệ khác",
}


@dataclass(frozen=True)
class Palette:
    """Foreground, accents and surface colors for one display mode."""

    background: str
    ink: str
    muted: str
    grid: str
    accent: str
    soft: str
    warning: str


LIGHT = Palette("#ffffff", "#162840", "#43566b", "#dce6ed", "#08786f", "#a6cfc9", "#b34828")
DARK = Palette("#101a28", "#eff5fa", "#c1cddb", "#344559", "#6adacf", "#376566", "#ff9e7c")


def number_label(value: int | float) -> str:
    """Format integer chart labels with Vietnamese thousands grouping."""
    if isinstance(value, int):
        return f"{value:,}".replace(",", ".")
    return f"{value:,.0f}".replace(",", ".")


def label_axis(axis: Axes, title: str, hint: str, palette: Palette) -> None:
    """Set a title and one explanatory line above a clean plot area."""
    axis.text(0, 1.13, title, transform=axis.transAxes, color=palette.ink, fontsize=14, weight="bold")
    axis.text(0, 1.045, hint, transform=axis.transAxes, color=palette.muted, fontsize=10)
    axis.set_facecolor(palette.background)
    axis.spines[:].set_visible(False)
    axis.tick_params(axis="both", length=0, pad=8, labelcolor=palette.muted, labelsize=10)


def plot_bars(
    axis: Axes, labels: list[str], values: list[int], colors: list[str], palette: Palette
) -> None:
    """Draw a comparison with exact values adjacent to each bar."""
    axis.set_xticks([])
    if not values:
        axis.set_yticks([])
        axis.text(0, 0.55, "Chưa có dữ liệu", transform=axis.transAxes, color=palette.muted)
        return
    bars = axis.barh(range(len(values)), values, height=0.58, color=colors)
    axis.set_yticks(range(len(labels)), labels)
    axis.bar_label(
        bars, labels=[number_label(value) for value in values], padding=7,
        fontsize=11, color=palette.ink, weight="bold",
    )
    axis.invert_yaxis()
    axis.set_xlim(0, max(1, max(values) * 1.32))


def plot_distribution(axis: Axes, clean: list[CleanOrder], palette: Palette) -> None:
    """Draw the boxplot and show individual orders, with IQR outliers in orange."""
    distribution = revenue_distribution(clean)
    hint = "Chưa có đơn hợp lệ"
    if distribution:
        hint = f"Trung vị {number_label(distribution.median)} VND  ·  {len(distribution.outliers)} ngoại lệ IQR"
    label_axis(axis, "Phân bố doanh thu mỗi đơn", hint, palette)
    axis.set_yticks([])
    if distribution is None:
        axis.set_xticks([])
        return
    counts = Counter(order.revenue_vnd for order in clean)
    axis.boxplot(
        [order.revenue_vnd for order in clean], orientation="horizontal", positions=[0.66],
        widths=0.28, showfliers=False, manage_ticks=False, whis=IQR_MULTIPLIER,
        patch_artist=True, boxprops={"facecolor": palette.soft, "edgecolor": palette.accent},
        medianprops={"color": palette.ink, "linewidth": 2},
        whiskerprops={"color": palette.accent}, capprops={"color": palette.accent},
    )
    for amount, count in counts.items():
        is_outlier = not distribution.lower_fence <= amount <= distribution.upper_fence
        y = np.linspace(0.12, 0.28, count) if count > 1 else [0.2]
        axis.scatter(
            [amount] * count, y, s=25, marker="D" if is_outlier else "o",
            color=palette.warning if is_outlier else palette.accent,
        )
    axis.set_ylim(0, 1)
    axis.set_axisbelow(True)
    axis.grid(axis="x", color=palette.grid)
    axis.xaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
    axis.xaxis.set_major_formatter(FuncFormatter(lambda value, _: number_label(value)))
    axis.set_xlabel("VND / đơn", color=palette.muted, labelpad=6)


def make_eda_figure(
    orders: list[CsvOrder], clean: list[CleanOrder], excluded: list[ExcludedOrder],
    *, dark: bool = False, include_header: bool = True,
) -> Figure:
    """Present raw statuses, exclusions, the revenue distribution and top customers."""
    palette = DARK if dark else LIGHT
    figure = Figure(figsize=(13.5, 8.3 if include_header else 6.8), layout="constrained", facecolor=palette.background)
    figure.get_layout_engine().set(w_pad=0.20, h_pad=0.10, hspace=0.16, wspace=0.10)
    ratios = (0.23, 1, 1.15) if include_header else (1, 1.15)
    grid = figure.add_gridspec(len(ratios), 2, height_ratios=ratios)
    if include_header:
        header = figure.add_subplot(grid[0, :])
        header.axis("off")
        header.text(0, 0.83, "Chất lượng dữ liệu đơn hàng", color=palette.ink, fontsize=24, weight="bold")
        header.text(
            0, 0.24, f"{len(orders)} dòng đầu vào   ·   {len(clean)} đơn hợp lệ   ·   {len(excluded)} dòng bị loại",
            color=palette.muted, fontsize=12,
        )

    statuses = Counter(order.status for order in orders).most_common()
    status_ax = figure.add_subplot(grid[-2, 0])
    label_axis(status_ax, "Trạng thái trong CSV gốc", "Số dòng theo trạng thái", palette)
    plot_bars(
        status_ax, [STATUS_LABELS.get(status, status) for status, _ in statuses],
        [count for _, count in statuses], [palette.accent] * len(statuses), palette,
    )

    reasons = Counter(order.reason for order in excluded)
    ranked_reasons = sorted(REASONS, key=reasons.__getitem__, reverse=True)
    reason_ax = figure.add_subplot(grid[-2, 1])
    label_axis(reason_ax, "Vì sao dòng bị loại", "Mỗi dòng được tính một lần", palette)
    plot_bars(
        reason_ax, [REASON_LABELS[reason] for reason in ranked_reasons],
        [reasons[reason] for reason in ranked_reasons],
        [palette.warning if reasons[reason] else palette.grid for reason in ranked_reasons], palette,
    )

    plot_distribution(figure.add_subplot(grid[-1, 0]), clean, palette)
    by_customer = summarize_revenue(clean)["revenue_by_customer"]
    ranked = sorted(by_customer.items(), key=lambda entry: (-entry[1], entry[0]))[:8]
    customer_ax = figure.add_subplot(grid[-1, 1])
    label_axis(customer_ax, "Khách hàng theo doanh thu", f"{len(ranked)} khách dẫn đầu · VND", palette)
    plot_bars(
        customer_ax, [customer for customer, _ in ranked], [revenue for _, revenue in ranked],
        [palette.accent] + [palette.soft] * max(0, len(ranked) - 1), palette,
    )
    return figure
