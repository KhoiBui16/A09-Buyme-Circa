"""Streamlit demo for the CSV audit and both checkout versions."""

import csv
import json
from dataclasses import asdict
from io import StringIO

import pandas as pd
import streamlit as st

from src import checkout_v2, starter
from src.checkout import OrderResult, format_results, read_orders_json, solve_batch
from src.eda_orders import ROOT, SOURCE_COLUMNS, audit_orders, make_eda_figure, read_orders_csv, summarize_revenue

AUDIT_PAGE = "Bài 1 · Kiểm tra đơn hàng"
V1_PAGE = "Bài 2 · Thanh toán v1"
V2_PAGE = "Bài 3 · Thanh toán v2"
OUTPUT_COLUMNS = ("id", "automatic_discount", "voucher_discount", "shipping", "total", "error")


def format_vnd(amount: int) -> str:
    """Format an integer for Vietnamese display."""
    return f"{amount:,}".replace(",", ".") + " VND"


def render_audit_page() -> None:
    """Read a sample or uploaded CSV and display the audit outputs."""
    st.header("Kiểm tra dữ liệu đơn hàng")
    st.write("Chọn CSV mẫu hoặc tải CSV UTF-8 có 5 cột: " + ", ".join(SOURCE_COLUMNS) + ".")
    st.caption("Header là dòng 1. Tỷ giá cố định theo đề bài: 1 USD = 24.900 VND.")
    mode = st.radio("Nguồn CSV", ("Dữ liệu mẫu", "Tải tệp CSV"), horizontal=True, key="audit_source")
    with st.form("audit_form"):
        uploaded = st.file_uploader("Tệp đơn hàng", type=["csv"]) if mode == "Tải tệp CSV" else None
        submitted = st.form_submit_button("Phân tích CSV", type="primary")

    if submitted:
        st.session_state.pop("audit_result", None)
        if mode == "Tải tệp CSV" and uploaded is None:
            st.error("Hãy chọn một tệp CSV.")
        else:
            try:
                if uploaded is None:
                    with (ROOT / "data" / "orders.csv").open(encoding="utf-8-sig", newline="") as source:
                        orders = read_orders_csv(source)
                else:
                    source = StringIO(uploaded.getvalue().decode("utf-8-sig"), newline="")
                    orders = read_orders_csv(source)
                clean, excluded = audit_orders(orders)
                st.session_state["audit_result"] = (mode, orders, clean, excluded)
            except (OSError, ValueError, csv.Error) as exc:
                st.error(f"Không đọc được CSV. {exc}")

    result = st.session_state.get("audit_result")
    if result is None or result[0] != mode:
        return
    _, orders, clean, excluded = result
    summary = summarize_revenue(clean)
    cols = st.columns(4)
    cols[0].metric("Dòng đầu vào", len(orders))
    cols[1].metric("Đơn hợp lệ", len(clean))
    cols[2].metric("Dòng bị loại", len(excluded))
    cols[3].metric("Doanh thu", format_vnd(summary["revenue_vnd"]))
    clean_tab, excluded_tab, chart_tab = st.tabs(("Đơn hợp lệ", "Dòng bị loại", "Biểu đồ"))
    with clean_tab:
        table = pd.DataFrame([asdict(order) for order in clean], columns=["order_id", "customer_id", "revenue_vnd"])
        st.dataframe(table, hide_index=True, width="stretch")
    with excluded_tab:
        table = pd.DataFrame([asdict(order) for order in excluded], columns=["row", "order_id", "reason"])
        st.dataframe(table, hide_index=True, width="stretch")
    with chart_tab:
        st.pyplot(
            make_eda_figure(orders, clean, excluded), width="stretch",
            alt="Trạng thái, lý do loại, phân bố doanh thu mỗi đơn và doanh thu theo khách hàng.",
        )


def input_table(orders: list[object], *, is_v2: bool) -> pd.DataFrame:
    """Build a preview preserving the distinction between JSON strings and numbers."""
    columns = ("id", "subtotal", "shipping", "eligible") if is_v2 else ("id", "subtotal", "shipping")
    rows = []
    for order in orders:
        if isinstance(order, dict):
            rows.append({key: json.dumps(order[key], ensure_ascii=True) for key in columns if key in order})
        else:
            rows.append({})
    return pd.DataFrame(rows, columns=columns)


def result_table(results: list[OrderResult]) -> pd.DataFrame:
    """Display nullable integer columns and JSON-compatible order IDs."""
    rows = []
    for result in results:
        row = dict(result)
        if row["id"] is not None and not isinstance(row["id"], str):
            row["id"] = json.dumps(row["id"], ensure_ascii=True)
        rows.append(row)
    table = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
    for column in OUTPUT_COLUMNS[1:-1]:
        table[column] = table[column].astype("Int64")
    return table


def render_compatibility_check() -> None:
    """Compare v1 and v2 on a fixed matrix with eligible equal to subtotal."""
    st.subheader("Kiểm tra tương thích với v1")
    st.write(
        "V2 dùng eligible để xét ngưỡng và tính giảm tự động. Ngưỡng miễn phí giao hàng "
        "và tổng thanh toán vẫn dùng subtotal đầy đủ. Khi eligible = subtotal, "
        "cả hai phiên bản phải trả cùng kết quả."
    )
    if not st.button("Kiểm tra tương thích v1/v2", key="compatibility"):
        return

    subtotals = (0, 580_000, 580_001, 916_666, 916_667, 1_169_999, 1_170_000, 1_000_000_000)
    orders = [
        {"id": f"R{index}", "subtotal": subtotal, "eligible": subtotal, "shipping": 30_000}
        for index, subtotal in enumerate(subtotals, start=1)
    ]
    results_v1 = solve_batch(orders, starter.solve)
    results_v2 = solve_batch(orders, checkout_v2.solve)
    comparison = [
        {
            "id": order["id"],
            "subtotal = eligible": order["subtotal"],
            "shipping đầu vào": order["shipping"],
            "Giảm v1": v1.get("automatic_discount"),
            "Giảm v2": v2.get("automatic_discount"),
            "Tổng v1": v1.get("total"),
            "Tổng v2": v2.get("total"),
            "Khớp toàn bộ": v1 == v2 and "error" not in v1,
        }
        for order, v1, v2 in zip(orders, results_v1, results_v2)
    ]
    matched = sum(case["Khớp toàn bộ"] for case in comparison)
    if matched == len(comparison):
        st.success(f"{matched}/{len(comparison)} trường hợp cho kết quả giống nhau.")
    else:
        st.error(f"{len(comparison) - matched}/{len(comparison)} trường hợp có khác biệt hoặc lỗi.")
    st.dataframe(pd.DataFrame(comparison), hide_index=True, width="stretch")


def render_checkout_page(*, is_v2: bool) -> None:
    """Accept sample, pasted JSON or an uploaded JSON document and show results."""
    version = "v2" if is_v2 else "v1"
    st.header(f"Tính thanh toán {version}")
    required_fields = "id, subtotal, shipping, eligible" if is_v2 else "id, subtotal, shipping"
    st.write(f"Mỗi đơn cần {required_fields}. Chọn nguồn đầu vào và bấm **Tính thanh toán**.")
    base = "eligible" if is_v2 else "subtotal"
    st.caption(
        f"Giảm 12% khi {base} > 580.000, làm tròn xuống và giới hạn 110.000 VND. "
        "Miễn phí giao hàng khi subtotal ≥ 1.170.000 VND. Voucher bằng 0."
    )
    if is_v2:
        st.caption("eligible là số nguyên từ 0 đến subtotal.")
    mode = st.radio(
        "Nguồn JSON", ("Dữ liệu mẫu", "Dán JSON", "Tải tệp JSON hoặc TXT"),
        horizontal=True, key=f"source_{version}",
    )
    with st.form(f"form_{version}"):
        document = None
        uploaded = None
        if mode == "Dán JSON":
            document = st.text_area(
                "Mảng JSON", height=180, key=f"document_{version}",
                placeholder='[{"id": "A1", "subtotal": 580001, "shipping": 30000'
                + (', "eligible": 580001' if is_v2 else "") + "}]",
            )
        elif mode == "Tải tệp JSON hoặc TXT":
            uploaded = st.file_uploader("Tệp UTF-8 chứa mảng JSON", type=["json", "txt"], key=f"upload_{version}")
        else:
            st.info(f"Sử dụng sample_{version}.json gồm 3 đơn.")
        submitted = st.form_submit_button("Tính thanh toán", type="primary")

    result_key = f"result_{version}"
    if submitted:
        st.session_state.pop(result_key, None)
        if mode == "Tải tệp JSON hoặc TXT" and uploaded is None:
            st.error("Hãy chọn một tệp JSON hoặc TXT.")
        else:
            try:
                if uploaded is not None:
                    document = uploaded.getvalue().decode("utf-8-sig")
                elif document is None:
                    document = (ROOT / "data" / f"sample_{version}.json").read_text(encoding="utf-8-sig")
                orders = read_orders_json(document)
                results = solve_batch(orders, checkout_v2.solve if is_v2 else starter.solve)
                st.session_state[result_key] = (mode, orders, results)
            except (OSError, ValueError) as exc:
                st.error(f"Không đọc được mảng JSON. {exc}")

    batch = st.session_state.get(result_key)
    if batch is not None and batch[0] == mode:
        _, orders, results = batch
        failed = sum("error" in result for result in results)
        cols = st.columns(3)
        cols[0].metric("Số phần tử", len(orders))
        cols[1].metric("Hợp lệ", len(orders) - failed)
        cols[2].metric("INVALID_INPUT", failed)
        input_tab, result_tab, json_tab = st.tabs(("Đầu vào", "Kết quả", "JSON đầu ra"), default="Kết quả")
        with input_tab:
            st.dataframe(input_table(orders, is_v2=is_v2), hide_index=True, width="stretch")
        with result_tab:
            st.dataframe(result_table(results), hide_index=True, width="stretch")
        with json_tab:
            output = format_results(results)
            st.code(output, language="json")
            st.download_button("Tải kết quả JSON", output + "\n", f"result_{version}.json", "application/json")

    if is_v2:
        st.divider()
        render_compatibility_check()


def main() -> None:
    """Switch between the CSV audit and the v1/v2 checkout pages."""
    st.set_page_config(page_title="A09 · Buyme Circa", layout="wide")
    st.title("A09 · Buyme Circa")
    page = st.sidebar.radio("Chọn bài", (AUDIT_PAGE, V1_PAGE, V2_PAGE), index=1, key="page")
    if page == AUDIT_PAGE:
        render_audit_page()
    else:
        render_checkout_page(is_v2=page == V2_PAGE)


if __name__ == "__main__":
    main()
