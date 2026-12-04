"""Presentation helpers for readable, sortable Streamlit tables."""

import json

import pandas as pd
import streamlit as st
from pandas.io.formats.style import Styler

from src.checkout import OrderResult

RESULT_COLUMNS = ("id", "automatic_discount", "voucher_discount", "shipping", "total", "error")


def money_column(label: str, help_text: str | None = None) -> dict:
    """Display money as a sortable integer with the unit in the header."""
    return st.column_config.NumberColumn(f"{label} (VND)", help=help_text, format="%.0f")


def show_table(data: pd.DataFrame | Styler, columns: dict | None = None) -> None:
    """Show an index-free table with room to scan row values."""
    st.dataframe(data, column_config=columns, hide_index=True, row_height=34, width="stretch")


def input_table(orders: list[object], *, is_v2: bool) -> pd.DataFrame:
    """Preview JSON values literally so strings, numbers and null remain distinct."""
    columns = ("id", "subtotal", "shipping", "eligible") if is_v2 else ("id", "subtotal", "shipping")
    rows = [
        {key: json.dumps(order[key], ensure_ascii=True) for key in columns if key in order}
        if isinstance(order, dict) else {}
        for order in orders
    ]
    return pd.DataFrame(rows, columns=columns)


def result_table(results: list[OrderResult]) -> pd.DataFrame:
    """Keep numeric result columns nullable when invalid orders omit money."""
    rows = []
    for result in results:
        row = dict(result)
        if row["id"] is not None and not isinstance(row["id"], str):
            row["id"] = json.dumps(row["id"], ensure_ascii=True)
        rows.append(row)
    table = pd.DataFrame(rows, columns=RESULT_COLUMNS)
    for column in RESULT_COLUMNS[1:-1]:
        table[column] = table[column].astype("Int64")
    table["error"] = table["error"].fillna("")
    return table


def show_results(results: list[OrderResult]) -> None:
    """Highlight totals and invalid rows while preserving numeric ordering."""
    dark = st.context.theme.type == "dark"
    total_color = "#6adacf" if dark else "#08786f"
    warning_color = "#ff9e7c" if dark else "#a73a25"
    styled = result_table(results).style.set_properties(
        subset=["total"], color=total_color, **{"font-weight": "bold"},
    )
    if results:
        styled = styled.map(
            lambda value: f"color: {warning_color}; font-weight: bold" if value else "",
            subset=["error"],
        )
    show_table(styled, {
        "id": st.column_config.TextColumn("Mã đơn", pinned=True),
        "automatic_discount": money_column("Giảm tự động"),
        "voucher_discount": money_column("Voucher"),
        "shipping": money_column("Phí giao hàng", "Phí sau khi xét miễn giao hàng"),
        "total": money_column("Tổng thanh toán"),
        "error": st.column_config.TextColumn("Lỗi"),
    })
