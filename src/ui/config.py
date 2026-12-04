"""Validate a proposed YAML and preview its effects on the smoke datasets."""

from dataclasses import asdict
from functools import partial

import pandas as pd
import streamlit as st

from src.audit.clean import audit_orders, summarize_revenue
from src.audit.csv_io import load_orders_csv
from src.checkout import solve_batch, solve_order
from src.checkout_io import read_orders_json
from src.config import Config, parse_config
from src.ui.audit import SMOKE_CSV
from src.ui.checkout import smoke_file
from src.ui.tables import money_column, show_table


def show_config_diff(current: Config, candidate: Config) -> None:
    """Display every setting that differs from the active file."""
    pairs = [
        ("audit.accepted_status", current.audit.accepted_status, candidate.audit.accepted_status),
        ("audit.exchange_rate_vnd.USD", current.audit.usd_to_vnd, candidate.audit.usd_to_vnd),
    ]
    for key, value in asdict(current.checkout).items():
        pairs.append((f"checkout.{key}", value, getattr(candidate.checkout, key)))
    changes = [(key, str(before), str(after)) for key, before, after in pairs if before != after]
    if not changes:
        st.caption("Các giá trị giống cấu hình đang dùng.")
        return
    show_table(pd.DataFrame(changes, columns=["Khóa", "Đang dùng", "Thử nghiệm"]))


def show_audit_preview(current: Config, candidate: Config) -> None:
    """Compare the audit counts and revenue on the same smoke CSV."""
    orders = load_orders_csv(SMOKE_CSV)
    before, removed_before = audit_orders(orders, current.audit)
    after, removed_after = audit_orders(orders, candidate.audit)
    st.subheader("Bài 1 · CSV smoke")
    show_table(pd.DataFrame(
        [
            ("Đang dùng", len(before), len(removed_before), summarize_revenue(before)["revenue_vnd"]),
            ("Thử nghiệm", len(after), len(removed_after), summarize_revenue(after)["revenue_vnd"]),
        ],
        columns=["Cấu hình", "Đơn hợp lệ", "Dòng bị loại", "Doanh thu"],
    ), {"Doanh thu": money_column("Doanh thu")})


def show_checkout_preview(current: Config, candidate: Config) -> None:
    """List smoke orders whose full checkout response changes."""
    rows = []
    for is_v2 in (False, True):
        orders = read_orders_json(smoke_file(is_v2).read_text(encoding="utf-8-sig"))
        before = solve_batch(orders, partial(solve_order, use_eligible=is_v2, rules=current.checkout))
        after = solve_batch(orders, partial(solve_order, use_eligible=is_v2, rules=candidate.checkout))
        for old, new in zip(before, after):
            if old != new:
                rows.append({
                    "Phiên bản": "v2" if is_v2 else "v1", "Mã đơn": new["id"],
                    "Giảm trước": old.get("automatic_discount"), "Giảm sau": new.get("automatic_discount"),
                    "Phí trước": old.get("shipping"), "Phí sau": new.get("shipping"),
                    "Tổng trước": old.get("total"), "Tổng sau": new.get("total"), "Lỗi sau": new.get("error"),
                })
    st.subheader("Bài 2 và 3 · Đơn smoke có thay đổi")
    if not rows:
        st.caption("Kết quả thanh toán của các đơn smoke giống cấu hình đang dùng.")
        return
    table = pd.DataFrame(rows)
    amount_columns = ("Giảm trước", "Giảm sau", "Phí trước", "Phí sau", "Tổng trước", "Tổng sau")
    for column in amount_columns:
        table[column] = table[column].astype("Int64")
    show_table(table, {column: money_column(column) for column in amount_columns})


def render_config(document: str, current: Config | None, load_error: str | None) -> None:
    """Show the active file and validate temporary edits in the browser."""
    st.header("Cấu hình nghiệp vụ")
    st.write("Kiểm tra các giá trị trước khi áp dụng. Chép YAML đã kiểm tra vào config.yaml để cập nhật cả CLI và Streamlit.")
    if load_error is not None:
        st.error(f"config.yaml đang lỗi. {load_error}")
    else:
        st.success("config.yaml hợp lệ.")
        with st.expander("Xem YAML đang dùng"):
            st.code(document, language="yaml")

    with st.form("config_check"):
        proposed = st.text_area("YAML thử nghiệm", value=document, height=310)
        submitted = st.form_submit_button("Kiểm tra YAML", type="primary")
    if not submitted:
        return
    try:
        candidate = parse_config(proposed)
    except ValueError as exc:
        st.error(str(exc))
        return
    st.success("YAML thử nghiệm hợp lệ.")
    if current is not None:
        show_config_diff(current, candidate)
        show_audit_preview(current, candidate)
        show_checkout_preview(current, candidate)
