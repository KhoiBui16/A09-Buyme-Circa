"""Streamlit input and result views shared by checkout v1 and v2."""

from functools import partial
from pathlib import Path

import pandas as pd
import streamlit as st

from src.checkout import solve_batch, solve_order
from src.checkout_io import format_results, read_orders_json
from src.config import ROOT, CheckoutRules
from src.ui.tables import input_table, money_column, show_results, show_table


def smoke_file(is_v2: bool) -> Path:
    """Return the version-specific demo payload."""
    return ROOT / "data" / "smoke" / ("v2.txt" if is_v2 else "v1.json")


def render_compatibility(rules: CheckoutRules) -> None:
    """Compare v1 and v2 around the current discount, cap and shipping thresholds."""
    st.subheader("Kiểm tra tương thích với v1")
    st.write("V2 dùng eligible để xét và tính giảm giá. Phí giao hàng và tổng vẫn dựa trên subtotal.")
    if not st.button("Kiểm tra tương thích v1/v2"):
        return
    cap_start = (
        (rules.discount_cap * 100 + rules.discount_percent - 1) // rules.discount_percent
        if rules.discount_percent else 0
    )
    subtotals = sorted({
        subtotal for subtotal in (
            0, rules.discount_threshold, rules.discount_threshold + 1, cap_start - 1, cap_start,
            rules.free_shipping_threshold - 1, rules.free_shipping_threshold, rules.max_amount,
        )
        if 0 <= subtotal <= rules.max_amount
    })
    comparisons = []
    for index, subtotal in enumerate(subtotals, start=1):
        order = {
            "id": f"R{index}", "subtotal": subtotal, "eligible": subtotal,
            "shipping": min(30000, rules.max_amount),
        }
        v1 = solve_order(order, use_eligible=False, rules=rules)
        v2 = solve_order(order, use_eligible=True, rules=rules)
        comparisons.append({
            "subtotal = eligible": subtotal,
            "Giảm v1": v1.get("automatic_discount"),
            "Giảm v2": v2.get("automatic_discount"),
            "Tổng v1": v1.get("total"),
            "Tổng v2": v2.get("total"),
            "Khớp toàn bộ": v1 == v2 and "error" not in v1,
        })
    matched = sum(row["Khớp toàn bộ"] for row in comparisons)
    message = f"{matched}/{len(comparisons)} trường hợp cho kết quả giống nhau."
    if matched == len(comparisons):
        st.success(message)
    else:
        st.error(message)
    show_table(pd.DataFrame(comparisons), {
        name: money_column(name) for name in ("subtotal = eligible", "Giảm v1", "Giảm v2", "Tổng v1", "Tổng v2")
    })


def render_checkout(rules: CheckoutRules, *, is_v2: bool) -> None:
    """Run one checkout version with bundled, pasted or uploaded JSON."""
    version = "v2" if is_v2 else "v1"
    base = "eligible" if is_v2 else "subtotal"
    st.header(f"Tính thanh toán {version}")
    st.caption(
        f"Giảm {rules.discount_percent}% khi {base} > {rules.discount_threshold}, "
        f"làm tròn xuống, trần {rules.discount_cap} VND. "
        f"Miễn phí giao hàng khi subtotal ≥ {rules.free_shipping_threshold} VND. Voucher bằng 0."
    )
    fields = "id, subtotal, shipping, eligible" if is_v2 else "id, subtotal, shipping"
    st.write(f"Trường đầu vào gồm {fields}. Số tiền là số nguyên, ví dụ 110000.")
    if is_v2:
        st.caption("eligible là số nguyên từ 0 đến subtotal.")

    mode = st.radio(
        "Nguồn JSON", ("Dữ liệu đề bài", "Dữ liệu smoke", "Dán JSON", "Tải tệp JSON hoặc TXT"),
        horizontal=True, key=f"source_{version}",
    )
    with st.form(f"checkout_{version}"):
        document, uploaded = None, None
        if mode == "Dán JSON":
            document = st.text_area("Mảng JSON", height=180, key=f"document_{version}")
        if mode == "Tải tệp JSON hoặc TXT":
            uploaded = st.file_uploader("Tệp UTF-8 chứa mảng JSON", type=["json", "txt"], key=f"file_{version}")
        submitted = st.form_submit_button("Tính thanh toán", type="primary")

    result_key = f"result_{version}"
    if submitted:
        st.session_state.pop(result_key, None)
        try:
            if uploaded is not None:
                document = uploaded.getvalue().decode("utf-8-sig")
            elif mode == "Tải tệp JSON hoặc TXT":
                raise ValueError("Hãy chọn một tệp JSON hoặc TXT.")
            elif document is None:
                source = (
                    smoke_file(is_v2) if mode == "Dữ liệu smoke"
                    else ROOT / "data" / f"sample_{version}.json"
                )
                document = source.read_text(encoding="utf-8-sig")
            orders = read_orders_json(document)
            solve = partial(solve_order, use_eligible=is_v2, rules=rules)
            results = solve_batch(orders, solve)
            st.session_state[result_key] = (mode, rules, orders, results)
        except (OSError, ValueError) as exc:
            st.error(f"Không đọc được mảng JSON. {exc}")

    saved = st.session_state.get(result_key)
    if saved is not None and saved[:2] == (mode, rules):
        _, _, orders, results = saved
        errors = sum("error" in result for result in results)
        for column, label, count in zip(
            st.columns(3), ("Số phần tử", "Hợp lệ", "Có lỗi"), (len(orders), len(orders) - errors, errors),
        ):
            column.metric(label, count, border=True)

        result_tab, input_tab, json_tab = st.tabs(("Kết quả", "Đầu vào", "JSON đầu ra"))
        with result_tab:
            scope = st.segmented_control("Hiển thị", ("Tất cả", "Hợp lệ", "Có lỗi"), default="Tất cả")
            visible = results
            if scope in ("Hợp lệ", "Có lỗi"):
                visible = [result for result in results if ("error" in result) == (scope == "Có lỗi")]
            show_results(visible)
        with input_tab:
            show_table(input_table(orders, is_v2=is_v2), {
                "id": st.column_config.TextColumn("Mã đơn", pinned=True),
                "subtotal": st.column_config.TextColumn("subtotal (VND)"),
                "shipping": st.column_config.TextColumn("shipping (VND)"),
                "eligible": st.column_config.TextColumn("eligible (VND)"),
            })
        with json_tab:
            output = format_results(results)
            st.code(output, language="json")
            st.download_button("Tải kết quả JSON", output + "\n", f"result_{version}.json", "application/json")

    if is_v2:
        st.divider()
        render_compatibility(rules)
