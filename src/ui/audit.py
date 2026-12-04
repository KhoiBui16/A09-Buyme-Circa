"""Interactive CSV audit preview for Bài 1."""

import csv
from dataclasses import asdict
from io import StringIO

import pandas as pd
import streamlit as st

from src.audit.charts import REASON_LABELS, make_eda_figure
from src.audit.clean import CLEAN_COLUMNS, EXCLUDED_COLUMNS, REASONS, audit_orders, summarize_revenue
from src.audit.csv_io import load_orders_csv, read_orders_csv
from src.audit.stats import revenue_distribution
from src.config import ROOT, AuditRules
from src.ui.tables import money_column, show_table

SAMPLE_CSV = ROOT / "data" / "orders.csv"
SMOKE_CSV = ROOT / "data" / "smoke" / "orders.csv"


def render_audit(rules: AuditRules) -> None:
    """Analyze an uploaded or bundled CSV and show charts and row details."""
    st.header("Chất lượng dữ liệu đơn hàng")
    st.caption(f"Header là dòng 1. Trạng thái hợp lệ: {rules.accepted_status}. Tỷ giá: 1 USD = {rules.usd_to_vnd} VND.")
    mode = st.radio("Nguồn CSV", ("Dữ liệu đề bài", "Dữ liệu smoke", "Tải tệp CSV"), horizontal=True)
    with st.form("audit"):
        uploaded = st.file_uploader("Tệp đơn hàng UTF-8", type=["csv"]) if mode == "Tải tệp CSV" else None
        submitted = st.form_submit_button("Phân tích CSV", type="primary")
    if submitted:
        st.session_state.pop("audit_result", None)
        try:
            if uploaded is not None:
                source = StringIO(uploaded.getvalue().decode("utf-8-sig"), newline="")
                orders = read_orders_csv(source)
            elif mode == "Tải tệp CSV":
                raise ValueError("Hãy chọn một tệp CSV.")
            else:
                orders = load_orders_csv(SMOKE_CSV if mode == "Dữ liệu smoke" else SAMPLE_CSV)
            clean, excluded = audit_orders(orders, rules)
            st.session_state["audit_result"] = (mode, rules, orders, clean, excluded)
        except (OSError, ValueError, csv.Error) as exc:
            st.error(f"Không phân tích được CSV. {exc}")

    result = st.session_state.get("audit_result")
    if result is None or result[:2] != (mode, rules):
        return
    _, _, orders, clean, excluded = result
    summary = summarize_revenue(clean)
    for column, label, value in zip(
        st.columns(4),
        ("Dòng đầu vào", "Đơn hợp lệ", "Dòng bị loại", "Doanh thu (VND)"),
        (len(orders), len(clean), len(excluded), f"{summary['revenue_vnd']:,}".replace(",", ".")),
    ):
        column.metric(label, value, border=True)

    chart_tab, clean_tab, excluded_tab = st.tabs(("Biểu đồ", "Đơn hợp lệ", "Dòng bị loại"))
    with chart_tab:
        st.pyplot(
            make_eda_figure(
                orders, clean, excluded, dark=st.context.theme.type == "dark", include_header=False,
            ),
            width="stretch", alt="Trạng thái, lý do loại, phân bố doanh thu và doanh thu theo khách hàng.",
        )
        distribution = revenue_distribution(clean)
        if distribution and distribution.outliers:
            st.subheader("Ngoại lệ IQR")
            rows = [asdict(order) for order in distribution.outliers]
            show_table(pd.DataFrame(rows), {"revenue_vnd": money_column("Doanh thu")})
    with clean_tab:
        show_table(pd.DataFrame([asdict(row) for row in clean], columns=CLEAN_COLUMNS), {
            "order_id": st.column_config.TextColumn("Mã đơn", pinned=True),
            "customer_id": st.column_config.TextColumn("Mã khách"),
            "revenue_vnd": money_column("Doanh thu"),
        })
    with excluded_tab:
        reason = st.selectbox("Lý do loại", ("Tất cả", *REASONS), format_func=lambda key: REASON_LABELS.get(key, key))
        rows = [asdict(row) for row in excluded if reason == "Tất cả" or row.reason == reason]
        show_table(pd.DataFrame(rows, columns=EXCLUDED_COLUMNS), {
            "row": st.column_config.NumberColumn("Dòng CSV", format="%.0f", pinned=True),
            "order_id": st.column_config.TextColumn("Mã đơn"),
            "reason": st.column_config.TextColumn("Mã lý do"),
        })
    st.caption("Các lần phân tích ở đây chỉ hiển thị kết quả. Dùng CLI để xuất CSV, JSON và ảnh.")
