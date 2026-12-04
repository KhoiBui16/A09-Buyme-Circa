"""Streamlit navigation for CSV audit, payments and configuration."""

import streamlit as st

from starter import parse_config

from src.config import CONFIG_PATH
from src.ui.audit import render_audit
from src.ui.config import render_config
from src.ui.payment import render_payment

AUDIT_PAGE = "Bài 1 · Kiểm tra đơn hàng"
V1_PAGE = "Bài 2 · Thanh toán v1"
V2_PAGE = "Bài 3 · Thanh toán v2"
CONFIG_PAGE = "Cấu hình"


def main() -> None:
    """Reload the active configuration and route to the selected page."""
    st.set_page_config(page_title="A09 · Buyme Circa", layout="wide")
    st.title("A09 · Buyme Circa")
    page = st.sidebar.radio("Chọn bài", (AUDIT_PAGE, V1_PAGE, V2_PAGE, CONFIG_PAGE))
    st.sidebar.caption("Chọn giao diện sáng hoặc tối trong phần Settings.")
    document = ""
    config = None
    error = None
    try:
        document = CONFIG_PATH.read_text(encoding="utf-8-sig")
        config = parse_config(document)
    except (OSError, ValueError) as exc:
        error = str(exc)

    if page == CONFIG_PAGE:
        render_config(document, config, error)
    elif config is None:
        st.error(f"Mở trang Cấu hình để kiểm tra config.yaml. {error}")
    elif page == AUDIT_PAGE:
        render_audit(config.audit)
    else:
        render_payment(config.payment, is_v2=page == V2_PAGE)


if __name__ == "__main__":
    main()
