# A09-Buyme-Circa

[starter.py](starter.py) chạy độc lập cả ba bài bằng Python chuẩn. [app.py](app.py) và CLI EDA dùng lại các hàm nghiệp vụ. Bản nộp gồm ba tệp kết quả Bài 1 và bộ kiểm thử Bài 1–3.

## Mục lục

1. [Cấu trúc thư mục](#1-cấu-trúc-thư-mục)
2. [Chạy độc lập](#2-chạy-độc-lập)
3. [EDA và giao diện](#3-eda-và-giao-diện)
4. [Kiểm thử theo đề bài](#4-kiểm-thử-theo-đề-bài)
5. [Kết quả và ghi chú](#5-kết-quả-và-ghi-chú)

## 1. Cấu trúc thư mục

```text
.
├── starter.py           # Quy tắc nghiệp vụ và CLI cho cả ba bài
├── app.py               # Điểm chạy Streamlit
├── config.yaml          # Tham số thử nghiệm của EDA và Streamlit
├── requirements.txt     # Thư viện cho EDA, Streamlit và pytest
├── data/                # orders.csv, report.txt và JSON mẫu v1/v2
│   └── smoke/           # CSV, JSON và TXT để kiểm tra thêm
├── docs/                # Đề bài, báo cáo Bài 1, hợp đồng thanh toán
├── outputs/             # clean.csv, excluded.csv, summary.json
├── asserts/             # Ảnh biểu đồ Bài 1
├── src/
│   ├── eda_orders.py     # CLI EDA và xuất biểu đồ
│   ├── config.py         # Đọc và xác thực YAML
│   ├── audit/            # Thống kê và biểu đồ
│   └── ui/               # Các trang Streamlit và bảng kết quả
├── scripts/             # setup.ps1 và run_tests.py
└── tests/
    ├── unit/            # Quy tắc, cấu hình và dữ liệu mẫu mở rộng
    └── e2e/             # CLI độc lập, stdin, xuất tệp và đối chiếu SQLite
```

Đọc [đề bài](docs/DE_BAI.md) trước. Với Bài 1, xem [báo cáo và cách đối chiếu](docs/BAI_1.md). Với Bài 2–3, xem [đầu vào, đầu ra, mã lỗi và các ngưỡng](docs/THANH_TOAN.md).

## 2. Chạy độc lập

Từ gốc repo, dùng Python 3.12. Có thể chép riêng `starter.py` và tệp đầu vào sang cùng một thư mục, rồi bỏ tiền tố `data/` khỏi đường dẫn.

```bash
python starter.py --audit data/orders.csv --output-dir verify-a09
python starter.py data/sample_v1.json
python starter.py --version v2 data/sample_v2.json
```

Bài 1 in tóm tắt và xuất ba tệp vào thư mục đã chọn, mặc định là `outputs/`. Dùng `--preview` để chỉ in tóm tắt, hoặc `--overwrite` để thay tệp đích. Bài 2 mặc định chạy v1. Cả hai phiên bản in mảng JSON lên stdout và đọc stdin khi bỏ đường dẫn tệp.

```powershell
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -Raw -Encoding UTF8 data/sample_v2.json | python starter.py --version v2
```

Trên Bash, dùng `python starter.py --version v2 < data/sample_v2.json`.

## 3. EDA và giao diện

Cài thư viện trước khi chạy EDA, Streamlit hoặc bộ kiểm thử. Trên Windows, [setup.ps1](scripts/setup.ps1) tạo môi trường Python 3.12 và cài thư viện.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
.\.venv\Scripts\Activate.ps1
```

Nếu PowerShell chặn kích hoạt, dùng `.\.venv\Scripts\python.exe` thay cho `python` trong các lệnh bên dưới.

Trên Ubuntu 24.04, cài `python3.12-venv` nếu thiếu rồi chạy:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

```bash
python -m src.eda_orders --output-dir verify-eda
python -m streamlit run app.py
```

EDA tạo thêm ảnh và in thống kê. Streamlit mở tại `http://localhost:8501`. Chọn bài, lấy mẫu hoặc đưa tệp vào, rồi bấm nút chạy. Có thể đổi sáng/tối trong **Settings → Theme**.

### Thử thay đổi cấu hình

`config.yaml` dùng cho Streamlit và EDA. Trang **Cấu hình** kiểm tra một bản YAML thử và hiển thị kết quả trước/sau. Có thể xem tác động của YAML khác trên CSV bằng `python -m src.eda_orders data/smoke/orders.csv --config config.preview.yaml --preview` sau khi tạo bản sao cấu hình đó.

## 4. Kiểm thử theo đề bài

```bash
python scripts/run_tests.py
python scripts/run_tests.py unit -k v1_boundary
python scripts/run_tests.py e2e
```

Terminal liệt kê tên ca và trạng thái pass/fail. Với các phép đối chiếu nghiệp vụ, terminal còn in quy tắc đang kiểm, đầu vào, kết quả mong đợi và kết quả thực tế. Dùng `--compact` nếu chỉ cần tiến độ và tổng kết. Runner trả mã thoát của pytest.

| Quy tắc cần đối chiếu | Tệp kiểm thử |
|---|---|
| Bài 1 · Ưu tiên lý do loại, số dòng CSV, giữ đơn 0, đổi USD và tổng doanh thu | [test_eda_orders.py](tests/unit/test_eda_orders.py) |
| Bài 2 · Ngưỡng giảm, trần, miễn phí giao hàng, kiểu dữ liệu và thứ tự mảng | [test_payment.py](tests/unit/test_payment.py) |
| Bài 3 · Điều kiện `eligible`, tính tiền theo đúng cơ sở và tương đương v1 khi `eligible = subtotal` | [test_payment.py](tests/unit/test_payment.py) |
| Cả ba bài · Chạy riêng `starter.py`, đọc tệp/stdin và đối chiếu kết quả CSV | [test_cli.py](tests/e2e/test_cli.py) |
| Dữ liệu mẫu mở rộng và cấu hình EDA/Streamlit | [test_smoke_data.py](tests/unit/test_smoke_data.py) · [test_config.py](tests/unit/test_config.py) |

## 5. Kết quả và ghi chú

- Bài 1 có **20 đơn hợp lệ, 30 dòng bị loại, doanh thu 9.822.100 VND**. C02 đứng đầu với 2.740.000 VND. [Các tệp kết quả](outputs/) · [Báo cáo Bài 1](docs/BAI_1.md)
- Cả hai mẫu thanh toán đều trả tổng 30000, 30001 và 609999 VND. Trường hợp v2 có `subtotal = 1170000`, `eligible = 580001` và phí gốc 30000 VND trả tổng 1100400 VND. [Ví dụ và các mốc](docs/THANH_TOAN.md)
- **131 ca kiểm thử đạt trên Windows, Python 3.12.4**. Hướng dẫn Ubuntu dùng để tái lập môi trường.
- Dữ liệu giả lập. CSV cần đủ năm cột, mã đơn và mã khách. Số tiền trống hoặc sai định dạng số nguyên đi vào `MISSING_AMOUNT` nếu đến bước kiểm tra tiền. Dữ liệu doanh thu hiện có chỉ đủ xếp hạng doanh thu theo khách.
- Dùng OpenAI Codex để triển khai, rà soát và soạn tài liệu. Kết quả được xác minh qua kiểm thử hàm, CLI độc lập và phép đối chiếu SQLite trong bộ test.
