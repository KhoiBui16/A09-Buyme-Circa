# A09-Buyme-Circa

Ba bài thực hành Python gồm kiểm tra doanh thu từ CSV, tính thanh toán v1 và mở rộng điều kiện giảm giá trong v2. Streamlit dùng cùng mã xử lý với các lệnh CLI. Kết quả Bài 1 có **20 đơn hợp lệ**, **30 dòng bị loại** và **9.822.100 VND** doanh thu. [Đề bài](docs/DE_BAI.md) · [Báo cáo Bài 1](docs/BAI_1.md)

## Tệp theo từng bài

Số dòng CSV bên dưới là số dòng dữ liệu. Với JSON, số hàng là số phần tử trong mảng và số cột là số trường của một phần tử.

| Bài | Tệp | Dữ liệu và vai trò |
|---|---|---|
| 1 | [data/orders.csv](data/orders.csv) | 50 dòng × 5 cột. `order_id` và `customer_id` là mã, `status` là trạng thái, `amount` là số tiền theo `currency`. CSV có 51 dòng tính cả header. |
| 1 | [data/report.txt](data/report.txt) | 1 dòng văn bản, gồm số dòng, doanh thu cộng thô và kết luận về lợi nhuận, ngân sách cần kiểm tra. |
| 1 | [src/eda_orders.py](src/eda_orders.py) · [docs/BAI_1.md](docs/BAI_1.md) · [asserts/orders_eda.png](asserts/orders_eda.png) | Mã EDA và xuất kết quả, báo cáo có sơ đồ khối và bảng thống kê, ảnh Matplotlib gồm 4 biểu đồ. |
| 1 | [outputs/clean.csv](outputs/clean.csv) | 20 dòng × 3 cột. `order_id,customer_id,revenue_vnd`. |
| 1 | [outputs/excluded.csv](outputs/excluded.csv) | 30 dòng × 3 cột. `row,order_id,reason`. |
| 1 | [outputs/summary.json](outputs/summary.json) | 1 object có 3 khóa. `valid_orders`, `revenue_vnd`, `revenue_by_customer`. Object con có 7 khách hàng hợp lệ. |
| 2 | [data/sample_v1.json](data/sample_v1.json) · [src/starter.py](src/starter.py) | Mẫu có 3 đơn × 3 trường. `id`, `subtotal`, `shipping`. `starter.py` đã được sửa để chạy v1. |
| 3 | [data/sample_v2.json](data/sample_v2.json) · [src/checkout_v2.py](src/checkout_v2.py) | Mẫu có 3 đơn × 4 trường, thêm `eligible`. Cả 3 đơn mẫu có `eligible = subtotal`. |
| 2 và 3 | [src/checkout.py](src/checkout.py) | Dùng chung kiểm tra mảng và từng đơn, công thức số nguyên và đọc/ghi JSON. Cả hai mẫu trả 3 phần tử × 5 trường hợp lệ. |
| 1, 2 và 3 | [src/app.py](src/app.py) · [tests/](tests/) | Demo theo từng bài, kiểm thử đơn vị và đầu cuối. |

[requirements.txt](requirements.txt) chốt phiên bản thư viện. Thư mục [scripts/](scripts/) chứa script cài môi trường Windows và lệnh chạy bộ kiểm thử.

## Yêu cầu và cách xử lý

### Bài 1 · Kiểm tra báo cáo doanh thu

Đọc CSV theo thứ tự. Header là dòng 1, bản ghi đầu bắt đầu ở dòng 2. Với mỗi mã đơn, ghi nhận lần đầu tiên rồi xét trạng thái `COMPLETED`, số tiền nguyên không âm và tiền tệ. Giá trị 0 được tính, ô trống giữ nguyên và bị loại theo quy tắc. Dùng tỷ giá cố định `VND = 1` và `USD = 24_900` để tính `revenue_vnd`.

Mỗi dòng bị loại nhận lý do đầu tiên khớp thứ tự `DUPLICATE → STATUS → MISSING_AMOUNT → NEGATIVE_AMOUNT → CURRENCY`. Báo cáo ghi rõ bản sao, dòng nguồn, các bất thường và cách đối chiếu. Kết quả IQR chỉ dùng mô tả phân bố doanh thu hợp lệ. [Báo cáo chi tiết](docs/BAI_1.md)

### Bài 2 · Thanh toán v1

- CLI đọc một mảng JSON từ đường dẫn hoặc stdin. Mỗi đơn có `id` là chuỗi duy nhất, `subtotal` và `shipping` là số nguyên trong khoảng [0, 1.000.000.000]. Boolean, chuỗi số, `null`, số thập phân và trường bắt buộc bị thiếu đều trả `INVALID_INPUT`. Bỏ qua trường dư.
- Khi `subtotal > 580_000`, giảm `min(subtotal * 12 // 100, 110_000)`. Phép chia nguyên làm tròn xuống. Phí giao hàng sau ưu đãi bằng 0 khi `subtotal >= 1_170_000`, dựa trên giá trị trước giảm. `voucher_discount` luôn là 0.
- `total = subtotal - automatic_discount - voucher_discount + shipping`, với `shipping` là phí sau ưu đãi. Kết quả hợp lệ có đúng 5 trường `id`, `automatic_discount`, `voucher_discount`, `shipping`, `total`. Phần tử lỗi chỉ có `id` và `error`. Mảng kết quả giữ thứ tự đầu vào và tiếp tục xử lý các phần tử sau đơn lỗi.

### Bài 3 · Thanh toán v2

Thêm `eligible` bắt buộc, là số nguyên trong khoảng [0, `subtotal`]. Thay cơ sở xét ngưỡng giảm 580.000 và tính giảm 12% bằng `eligible`, giữ trần 110.000 VND. Miễn phí giao hàng vẫn xét `subtotal` và tổng thanh toán vẫn dùng toàn bộ `subtotal`. Quy tắc xác thực và schema đầu ra giữ như v1. Cuối trang v2 có nút so sánh đầy đủ kết quả của hai phiên bản trên 8 ca có `eligible = subtotal`.

## Cài đặt

Chạy tại thư mục gốc của repo. Dùng Python 3.12 và Git. URL SSH cần GitHub SSH key, URL HTTPS dùng được để clone repo công khai.

```bash
git clone git@github.com:KhoiBui16/A09-Buyme-Circa.git
cd A09-Buyme-Circa
```

### Windows PowerShell

Chạy script cài đặt để tạo `.venv`, tải thư viện và kiểm tra tương thích. Các lệnh sau gọi trực tiếp Python trong môi trường ảo.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe scripts/run_tests.py
```

### Ubuntu 24.04

```bash
sudo apt update
sudo apt install python3.12 python3.12-venv git
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python scripts/run_tests.py
```

Các lệnh bên dưới dùng `python` trong môi trường đã kích hoạt. Trên Windows có thể gọi `.\.venv\Scripts\python.exe` tương ứng.

## Chạy và xem kết quả

### Bài 1

```bash
python -m src.eda_orders
```

Lệnh in thống kê EDA ra stdout, tái tạo ba tệp trong `outputs/` và ảnh `asserts/orders_eda.png`. Dùng `--output-dir` và `--figure` khi muốn xuất sang đường dẫn khác.

```bash
python -m src.eda_orders data/orders.csv --output-dir verify-a09 --figure verify-a09/orders_eda.png
```

### Bài 2 và Bài 3

```bash
python -m src.starter data/sample_v1.json
python -m src.checkout_v2 data/sample_v2.json
python -m src.checkout_v2 < data/sample_v2.json
```

Lệnh stdin trên dùng Bash. Trên PowerShell dùng pipe sau.

```powershell
Get-Content -Raw -Encoding UTF8 data/sample_v2.json | .\.venv\Scripts\python.exe -m src.checkout_v2
```

Kết quả chạy mẫu giống nhau giữa v1 và v2. Cả hai khoản giảm đều bằng 0, phí giao hàng giữ ở 30.000 VND.

| ID | Giảm tự động | Voucher | Giao hàng | Tổng thanh toán (VND) |
|---|---:|---:|---:|---:|
| S1 | 0 | 0 | 30.000 | 30.000 |
| S2 | 0 | 0 | 30.000 | 30.001 |
| S3 | 0 | 0 | 30.000 | 609.999 |

Ví dụ v2 khi `subtotal = 1.170.000`, `eligible = 580.001` và phí gốc 30.000 VND, kết quả giảm 69.600 VND, miễn phí giao hàng và tổng là **1.100.400 VND**.

### Demo Streamlit

```bash
python -m streamlit run src/app.py
```

Mở `http://localhost:8501` rồi chọn bài ở thanh bên.

1. **Bài 1** chọn CSV mẫu hoặc **Tải tệp CSV** rồi bấm **Phân tích CSV**. Xem đơn hợp lệ, dòng bị loại và biểu đồ trong các tab.
2. **Bài 2 và Bài 3** chọn **Dữ liệu mẫu**, **Dán JSON** hoặc **Tải tệp JSON hoặc TXT**. Tệp `.txt` phải chứa một mảng JSON UTF-8. Bấm **Tính thanh toán** để xem bảng đầu vào, kết quả và JSON có thể tải xuống. Các ô tiền trống trong bảng kết quả biểu thị trường vắng mặt ở phần tử lỗi.
3. **Bài 3** cuộn tới **Kiểm tra tương thích với v1**, bấm **Kiểm tra tương thích v1/v2** và đọc cột **Khớp toàn bộ**.

## Kiểm thử và đối chiếu

```bash
python scripts/run_tests.py unit
python scripts/run_tests.py e2e
python scripts/run_tests.py
```

Runner dùng cùng trình thông dịch Python, trả mã thoát của pytest và in 5 ca chậm nhất. Chạy trên **Windows, Python 3.12.4**, với **91 ca đạt trong 5,67 giây**. Hướng dẫn Ubuntu dành cho người chạy lại.

| Bộ kiểm thử | Ca đạt | Phạm vi đã kiểm tra |
|---|---:|---|
| [Unit thanh toán](tests/unit/test_checkout.py) | 75 | Mốc giảm 580.000/580.001, làm tròn và chạm trần ở 916.666/916.667, mốc miễn phí 1.169.999/1.170.000, biên 1 tỷ, kiểu sai, trường thiếu, ID trùng và hồi quy v2 với 33 tổ hợp `eligible = subtotal`. |
| [Unit EDA](tests/unit/test_eda_orders.py) | 6 | Đủ 5 lý do theo ưu tiên, ghi dòng vật lý, giữ đơn 0, đổi USD, kiểm tra schema, rỗng và nhận diện ngoại lệ IQR. |
| [E2E CLI](tests/e2e/test_cli.py) | 7 | Tệp và stdin cho cả hai bản, mảng có đơn lỗi lẫn đơn hợp lệ, lỗi cấp tài liệu, và đối chiếu từng bản ghi CSV với SQLite độc lập. |
| [E2E Streamlit](tests/e2e/test_streamlit_app.py) | 3 | Điều hướng ba bài, mẫu, tải CSV/TXT, dán JSON, lỗi và bảng kết quả, kiểm tra 8/8 ca tương thích. Dùng Streamlit AppTest. |

Smoke test riêng trên Chromium đã chạy luồng tải kết quả JSON của v1, nhập TXT và đối chiếu v1/v2 ở v2, xem biểu đồ và tổng doanh thu của Bài 1.

Để kiểm tra Bài 1, mở `excluded.csv` và tìm trực tiếp chỉ số `row` trong CSV gốc. Kiểm tra `50 = 20 + 30`, cộng cột `revenue_vnd` trong `clean.csv` và cộng lại từ `revenue_by_customer`. Cả hai phép cộng cho 9.822.100 VND. Có thể xem truy vấn đối chiếu bằng SQLite trong kiểm thử E2E. [Cách đối chiếu và các dòng đặc biệt](docs/BAI_1.md#đối-chiếu-doanh-thu-và-bản-nháp)

## Giả định, giới hạn và sử dụng AI

- Dữ liệu giả lập. CSV dự kiến có đủ năm cột và mã đơn, mã khách hàng có dữ liệu. Cột tiền trống hoặc giá trị khác định dạng số nguyên được xếp vào `MISSING_AMOUNT` khi đến bước kiểm tra tiền. EDA đếm riêng chuỗi sai định dạng. Nếu cấu trúc dòng hoặc header sai, chương trình báo lỗi cấu trúc.
- Dùng khóa `total` theo đề bài. Với ID JSON bị lặp, lần đầu giữ quyền sử dụng ID, các lần sau trả `INVALID_INPUT`. Nếu thiếu ID, đầu ra dùng `null`. Sai cú pháp hoặc tài liệu cấp cao không phải mảng là lỗi CLI `INVALID_JSON_INPUT` trên stderr với mã thoát 2. Mảng JSON hợp lệ có thể chứa phần tử lỗi và vẫn trả mã thoát 0.
- Bài 1 dùng tỷ giá theo đề. Bài 2 và 3 tính toàn bộ tiền bằng số nguyên VND. Doanh thu đơn không đủ để suy ra lợi nhuận hoặc hiệu quả ngân sách ưu đãi. [Phân tích dữ liệu cần thêm](docs/BAI_1.md#lợi-nhuận-và-ngân-sách-ưu-đãi)
- Dùng OpenAI Codex để đọc yêu cầu, triển khai mã, viết kiểm thử và soạn tài liệu. Đối chiếu kết quả với dữ liệu gốc bằng SQLite và kiểm tra qua CLI, AppTest và Chromium trên Windows. [Tài liệu Streamlit AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest)
