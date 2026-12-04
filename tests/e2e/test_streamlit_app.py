"""Run Streamlit widget events through the app, validation and result tables."""

from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.app import AUDIT_PAGE, V2_PAGE

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def app() -> AppTest:
    """Start a clean Streamlit session at the default v1 page."""
    app = AppTest.from_file(str(ROOT / "src" / "app.py"), default_timeout=20).run()
    assert not app.exception
    return app


def press(app: AppTest, label: str) -> None:
    """Click the button with the specified label and run the app."""
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def test_audit_sample_and_upload(app: AppTest) -> None:
    app.sidebar.radio(key="page").set_value(AUDIT_PAGE).run()
    press(app, "Phân tích CSV")
    assert [metric.value for metric in app.metric] == ["50", "20", "30", "9.822.100 VND"]
    assert app.dataframe[1].value.shape == (30, 3)

    app.radio(key="audit_source").set_value("Tải tệp CSV").run()
    payload = b"order_id,customer_id,status,amount,currency\nA,C1,COMPLETED,2,USD\n"
    app.file_uploader[0].upload("orders.csv", payload, "text/csv")
    press(app, "Phân tích CSV")
    assert app.dataframe[0].value["revenue_vnd"].tolist() == [49_800]
    assert app.dataframe[1].value.empty


def test_v1_sample_and_pasted_errors(app: AppTest) -> None:
    press(app, "Tính thanh toán")
    assert app.dataframe[0].value.shape == (3, 3)
    assert app.dataframe[1].value["total"].tolist() == [30_000, 30_001, 609_999]
    assert app.download_button[0].label == "Tải kết quả JSON"

    app.radio(key="source_v1").set_value("Dán JSON").run()
    app.text_area(key="document_v1").input('[{"id":"bad","subtotal":false,"shipping":5},'
                                          '{"id":"ok","subtotal":580001,"shipping":30000}]')
    press(app, "Tính thanh toán")
    result = app.dataframe[1].value
    assert result["error"].iloc[0] == "INVALID_INPUT"
    assert pd.isna(result["total"].iloc[0])
    assert result["total"].iloc[1] == 540_401

    app.text_area(key="document_v1").input("{}")
    press(app, "Tính thanh toán")
    assert "mảng JSON" in app.error[0].value
    assert not app.dataframe


def test_v2_upload_and_compatibility(app: AppTest) -> None:
    app.sidebar.radio(key="page").set_value(V2_PAGE).run()
    press(app, "Tính thanh toán")
    assert app.dataframe[0].value.shape == (3, 4)
    assert app.dataframe[1].value["total"].tolist() == [30_000, 30_001, 609_999]

    app.radio(key="source_v2").set_value("Tải tệp JSON hoặc TXT").run()
    press(app, "Tính thanh toán")
    assert "Hãy chọn" in app.error[0].value
    payload = b'\xef\xbb\xbf[{"id":"v2","subtotal":1170000,"eligible":580001,"shipping":30000}]'
    app.file_uploader(key="upload_v2").upload("checkout.txt", payload, "text/plain")
    press(app, "Tính thanh toán")
    result = app.dataframe[1].value.iloc[0]
    assert (result["automatic_discount"], result["shipping"], result["total"]) == (69_600, 0, 1_100_400)

    press(app, "Kiểm tra tương thích v1/v2")
    assert "8/8" in app.success[0].value
    assert app.dataframe[2].value["Khớp toàn bộ"].all()
