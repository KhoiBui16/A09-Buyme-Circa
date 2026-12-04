# A09-Buyme-Circa

Một tệp [starter.py](starter.py) ở gốc chạy độc lập cả ba bài bằng Python. Tệp này chứa các hàm nghiệp vụ mà EDA và Streamlit gọi lại. Kết quả Bài 1 có **20 đơn hợp lệ**, **30 dòng bị loại** và **9.822.100 VND** doanh thu. [Đề bài](docs/DE_BAI.md) · [Báo cáo Bài 1](docs/BAI_1.md)

## Chạy riêng bằng starter.py

Các lệnh sau chạy tại gốc repo, dùng thư viện chuẩn của Python và các tệp đầu vào. Có thể gửi riêng `starter.py` cùng tệp đầu vào cần chấm. Nếu chép chúng vào cùng một thư mục, dùng `orders.csv`, `sample_v1.json` hoặc `sample_v2.json` thay cho đường dẫn có `data/`.

```bash
# Bài 1 xuất clean.csv, excluded.csv, summary.json vào một thư mục mới
python starter.py --audit data/orders.csv --output-dir verify-a09

# Bài 2 giữ cách chạy v1 từ mẫu gốc
python starter.py data/sample_v1.json

# Bài 3 gọi v2 với cùng giao diện JSON
python starter.py --version v2 data/sample_v2.json
```

Khi không truyền đường dẫn JSON, v1 hoặc v2 đọc stdin và ghi mảng kết quả lên stdout. Trên Bash dùng `python starter.py --version v2 < data/sample_v2.json`. Với PowerShell, dùng pipe UTF-8.

```powershell
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -Raw -Encoding UTF8 data/sample_v2.json | python starter.py --version v2
```

Bài 1 cũng in tóm tắt JSON lên stdout. `--preview` chỉ in tóm tắt, còn `--overwrite` cho phép thay các tệp đích đã tồn tại. Mặc định đầu ra nằm trong `./outputs/` tính từ thư mục chạy. Biểu đồ và phân tích phân bố được chạy riêng ở phần EDA bổ sung.

Để chấm qua hàm Python, nhập `solve(order)` cho v1, `solve_v2(order)` cho v2 hoặc `audit_orders(orders)` cho Bài 1 từ module `starter`. Dữ liệu cho `audit_orders` được đọc bằng `load_orders_csv(path)`. Khi bỏ qua `--config`, CLI dùng các quy tắc đề bài tích hợp trong tệp. Chỉ truyền `--config config.yaml` khi muốn dùng YAML riêng. Tùy chọn này cần PyYAML và báo lỗi nếu tệp được chọn thiếu hoặc sai.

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
| 2 | [data/sample_v1.json](data/sample_v1.json) | Mẫu có 3 đơn × 3 trường gồm `id`, `subtotal`, `shipping`. |
| 3 | [data/sample_v2.json](data/sample_v2.json) | Mẫu có 3 đơn × 4 trường, thêm `eligible`. Cả 3 đơn mẫu có `eligible = subtotal`. Hai mẫu v1 và v2 đều trả 3 phần tử × 5 trường hợp lệ. |
| 1, 2 và 3 | [starter.py](starter.py) | Mã nguồn độc lập để đọc dữ liệu, áp dụng quy tắc của đề và xuất kết quả. |
| 1, 2 và 3 | [config.yaml](config.yaml) · [src/config.py](src/config.py) | Tham số nghiệp vụ tùy chọn và đường dẫn mặc định của EDA/Streamlit. Hàm xác thực YAML nằm trong starter. |
| 1, 2 và 3 | [src/app.py](src/app.py) · [src/ui/](src/ui/) | Demo Streamlit gọi các hàm từ starter. [payment.py](src/ui/payment.py) là trang trình bày kết quả v1/v2. |

EDA bổ sung dùng [stats.py](src/audit/stats.py) để tính thống kê, [charts.py](src/audit/charts.py) để vẽ biểu đồ và [eda_orders.py](src/eda_orders.py) để chạy phân tích từ CLI.

[requirements.txt](requirements.txt) chốt phiên bản thư viện. Thư mục [scripts/](scripts/) chứa script cài môi trường Windows và lệnh chạy bộ kiểm thử.

## Yêu cầu và cách xử lý

### Bài 1 · Kiểm tra báo cáo doanh thu

Đọc CSV theo thứ tự. Header là dòng 1, bản ghi đầu bắt đầu ở dòng 2. Với mỗi mã đơn, ghi nhận lần đầu tiên rồi xét trạng thái `COMPLETED`, số tiền nguyên không âm và tiền tệ. Giá trị 0 được tính, ô trống giữ nguyên và bị loại theo quy tắc. Cấu hình mặc định dùng `VND = 1` và `USD = 24900` để tính `revenue_vnd`.

Mỗi dòng bị loại nhận lý do đầu tiên khớp thứ tự `DUPLICATE → STATUS → MISSING_AMOUNT → NEGATIVE_AMOUNT → CURRENCY`. Báo cáo ghi rõ bản sao, dòng nguồn, các bất thường và cách đối chiếu. Kết quả IQR chỉ dùng mô tả phân bố doanh thu hợp lệ. [Báo cáo chi tiết](docs/BAI_1.md)

### Bài 2 · Thanh toán v1

- CLI đọc một mảng JSON từ đường dẫn hoặc stdin. Mỗi đơn có `id` là chuỗi duy nhất, `subtotal` và `shipping` là số nguyên trong khoảng [0, 1.000.000.000]. Boolean, chuỗi số, `null`, số thập phân và trường bắt buộc bị thiếu đều trả `INVALID_INPUT`. Bỏ qua trường dư.
- Khi `subtotal > 580000`, giảm `min(subtotal * 12 // 100, 110000)`. Phép chia nguyên làm tròn xuống. Phí giao hàng sau ưu đãi bằng 0 khi `subtotal >= 1170000`, dựa trên giá trị trước giảm. `voucher_discount` luôn là 0.
- `total = subtotal - automatic_discount - voucher_discount + shipping`, với `shipping` là phí sau ưu đãi. Kết quả hợp lệ có đúng 5 trường `id`, `automatic_discount`, `voucher_discount`, `shipping`, `total`. Phần tử lỗi chỉ có `id` và `error`. Mảng kết quả giữ thứ tự đầu vào và tiếp tục xử lý các phần tử sau đơn lỗi.

### Bài 3 · Thanh toán v2

Thêm `eligible` bắt buộc, là số nguyên trong khoảng [0, `subtotal`]. Thay cơ sở xét ngưỡng và tính giảm 12% bằng `eligible`, giữ trần 110000 VND. Miễn phí giao hàng vẫn xét `subtotal` và tổng thanh toán vẫn dùng toàn bộ `subtotal`. Cuối trang v2 có nút so sánh đầy đủ kết quả hai phiên bản khi `eligible = subtotal`. Với cấu hình mặc định, nút chạy 8 ca tại các biên của đề.

## Cài đặt cho EDA, Streamlit và bộ kiểm thử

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

## Phân tích bổ sung và kết quả chạy mẫu

### EDA và biểu đồ Bài 1

| Mục đích | Lệnh |
|---|---|
| Xem thống kê EDA trên stdout mà không tạo hay ghi đè tệp | `python -m src.eda_orders --preview` |
| Xuất bản chạy mới cùng ảnh vào một thư mục mới | `python -m src.eda_orders data/orders.csv --output-dir verify-a09` |
| Tạo lại có chủ đích bản nộp trong `outputs/` và ảnh trong `asserts/` | `python -m src.eda_orders --overwrite` |

Dùng `--figure` để chỉ định đường dẫn ảnh riêng. Khi có bất kỳ tệp đích nào đã tồn tại, CLI từ chối xuất nếu thiếu `--overwrite`. Cờ này cho phép thay các tệp đầu ra. CSV nguồn và YAML đang đọc được bảo vệ. Phân tích CSV trên Streamlit chỉ phục vụ xem trước và không ghi tệp.

### Kết quả thanh toán từ starter.py

Kết quả chạy mẫu giống nhau giữa v1 và v2. Cả hai khoản giảm đều bằng 0, phí giao hàng giữ ở 30.000 VND.

| ID | Giảm tự động | Voucher | Giao hàng | Tổng thanh toán (VND) |
|---|---:|---:|---:|---:|
| S1 | 0 | 0 | 30.000 | 30.000 |
| S2 | 0 | 0 | 30.000 | 30.001 |
| S3 | 0 | 0 | 30.000 | 609.999 |

Ví dụ v2 khi `subtotal = 1170000`, `eligible = 580001` và phí gốc 30000 VND, kết quả giảm 69600 VND, miễn phí giao hàng và tổng là **1100400 VND**.

### Demo Streamlit

```bash
python -m streamlit run src/app.py
```

Mở `http://localhost:8501` rồi chọn bài ở thanh bên. Đổi sáng/tối tại menu **⋮ → Settings → Theme**, biểu đồ đổi màu theo giao diện. [Tài liệu theme của Streamlit](https://docs.streamlit.io/develop/concepts/configuration/theming)

1. **Bài 1** chọn dữ liệu gốc, **Dữ liệu smoke** hoặc **Tải tệp CSV**, rồi bấm **Phân tích CSV**. Xem biểu đồ, bảng đơn hợp lệ và bảng dòng bị loại có bộ lọc theo lý do.
2. **Bài 2 và Bài 3** chọn dữ liệu gốc, **Dữ liệu smoke**, **Dán JSON** hoặc **Tải tệp JSON hoặc TXT**. Tệp TXT chứa một mảng JSON UTF-8. Bấm **Tính thanh toán** để lọc hợp lệ/có lỗi, xem đầu vào hoặc tải JSON đầy đủ.
3. **Bài 3** bấm **Kiểm tra tương thích v1/v2** và đọc cột **Khớp toàn bộ**.
4. **Cấu hình** xem YAML đang dùng. Sửa phần **YAML thử nghiệm**, bấm **Kiểm tra YAML** và xem giá trị nào đổi, doanh thu CSV trước/sau và các đơn thanh toán smoke bị ảnh hưởng. Các giá trị thử chỉ được áp dụng trong màn hình đối chiếu. Lưu thay đổi vào `config.yaml` và bấm chạy lại để áp dụng cho dữ liệu của bạn.

### Tệp smoke để tự thử

Có thể chọn **Dữ liệu smoke** trong từng trang hoặc tải đúng tệp trong bảng lên. Tất cả các dòng trong mỗi tệp đều có kiểm thử trực tiếp trên hàm nghiệp vụ.

| Tệp | Kích thước | Kết quả theo cấu hình mặc định |
|---|---|---|
| [data/smoke/orders.csv](data/smoke/orders.csv) | 11 dòng × 5 cột | 6 đơn hợp lệ, 5 dòng bị loại với đủ 5 lý do, tổng 1088800 VND. T01 (0 VND) và T06 (900000 VND) là hai ngoại lệ IQR hợp lệ. |
| [data/smoke/v1.json](data/smoke/v1.json) | 10 phần tử × 3 trường | 7 hợp lệ và 3 lỗi. V1-ROUND giảm 69600 VND, V1-FREE tổng 1060000 VND. |
| [data/smoke/v2.txt](data/smoke/v2.txt) | 8 phần tử, 4 trường dự kiến, 1 phần tử thiếu `eligible` | 5 hợp lệ và 3 lỗi. V2-INELIGIBLE có giảm 0 và phí 0 dù subtotal đạt ngưỡng miễn phí. V2-ROUND tổng 1100400 VND. |

### Thử thay đổi cấu hình

Ngưỡng giảm, phần trăm, trần, ngưỡng miễn giao hàng, giới hạn tiền, trạng thái và tỷ giá có thể được thay qua [config.yaml](config.yaml). Streamlit và CLI EDA đọc tệp repo theo mặc định. `starter.py` đọc YAML khi truyền `--config` và có thể cài riêng PyYAML bằng `python -m pip install PyYAML==6.0.4`. Ghi số tiền như `110000` bằng chữ số, không dấu nháy. Python hỗ trợ dấu gạch dưới để nhóm chữ số trong mã nguồn. JSON và bộ xác thực YAML của bài dùng dạng `110000`. [Tài liệu cú pháp số nguyên Python](https://docs.python.org/3.12/reference/lexical_analysis.html#integer-literals)

Để thử mà vẫn giữ cấu hình mặc định, tạo bản sao `config.preview.yaml` hoặc dùng ô **YAML thử nghiệm**. Đổi `USD` từ `24900` thành `25000`, `discount_cap` từ `110000` thành `90000` và `free_shipping_threshold` từ `1170000` thành `1200000`.

| Ca smoke | Đang dùng (VND) | Sau khi đổi (VND) | Nguyên nhân |
|---|---:|---:|---|
| Tổng doanh thu CSV | 1088800 | 1089000 | T03 có 2 USD, tỷ giá tăng 100 VND/USD. |
| V1-FREE | 1060000 | 1110000 | Giảm ít hơn 20000 và cộng lại phí giao hàng 30000. |
| V2-ROUND | 1100400 | 1130400 | Khoản giảm giữ ở 69600, phí giao hàng tăng lên 30000. |
| V2-CAP | 1089999 | 1109999 | Khoản giảm chạm trần mới 90000, phí giữ nguyên. |

```bash
python starter.py --audit data/smoke/orders.csv --config config.preview.yaml --preview
python starter.py --audit data/smoke/orders.csv --config config.preview.yaml --output-dir verify-smoke
python starter.py data/smoke/v1.json --config config.preview.yaml
python starter.py --version v2 data/smoke/v2.txt --config config.preview.yaml
```

Bộ kiểm thử mặc định đối chiếu cấu hình của đề. Để so sánh trước và sau, chạy bản YAML thử như trên và xem các ca đổi kết quả trong giao diện Cấu hình.

## Kiểm thử và đối chiếu

```bash
python scripts/run_tests.py unit
python scripts/run_tests.py e2e
python scripts/run_tests.py
```

Runner dùng cùng trình thông dịch Python, trả mã thoát của pytest và in 5 ca chậm nhất. Kết quả trên **Windows, Python 3.12.4** là **128 ca đạt trong 6,99 giây**. Bộ tự động tập trung vào hàm nghiệp vụ, bộ đọc dữ liệu và các lệnh CLI.

| Bộ kiểm thử | Ca đạt | Phạm vi đã kiểm tra |
|---|---:|---|
| [Unit thanh toán](tests/unit/test_payment.py) | 76 | Mốc giảm 580.000/580.001, làm tròn và chạm trần ở 916.666/916.667, mốc miễn phí 1.169.999/1.170.000, biên 1 tỷ, kiểu sai, trường thiếu, ID trùng và hồi quy v2 với 33 tổ hợp `eligible = subtotal`. |
| [Unit EDA](tests/unit/test_eda_orders.py) | 12 | Ưu tiên đủ 5 lý do, ghi số dòng vật lý, giữ đơn 0, đổi USD, xác thực CSV và nhận diện ngoại lệ IQR. |
| [Unit YAML](tests/unit/test_config.py) | 24 | Giá trị mặc định, sai kiểu và sai cú pháp, khóa lặp/thiếu/lạ, các ngưỡng và tác động khi đổi cấu hình. |
| [Unit smoke](tests/unit/test_smoke_data.py) | 3 | Đối chiếu mọi đơn smoke v1/v2 và kết quả audit CSV gồm cả ngoại lệ hợp lệ. |
| [E2E CLI](tests/e2e/test_cli.py) | 13 | Chép riêng `starter.py` ra thư mục tạm và chạy cả ba bài với thư viện chuẩn. Kiểm tra YAML tùy chọn, xem trước, chặn ghi đè và đối chiếu CSV với SQLite. |

Đã xác nhận bốn trang Streamlit gọi được các hàm sau khi chuyển mã nghiệp vụ vào starter.

Để kiểm tra Bài 1, mở `excluded.csv` và tìm trực tiếp chỉ số `row` trong CSV gốc. Kiểm tra `50 = 20 + 30`, cộng cột `revenue_vnd` trong `clean.csv` và cộng lại từ `revenue_by_customer`. Cả hai phép cộng cho 9.822.100 VND. Có thể xem truy vấn đối chiếu bằng SQLite trong kiểm thử E2E. [Cách đối chiếu và các dòng đặc biệt](docs/BAI_1.md#đối-chiếu-doanh-thu-và-bản-nháp)

## Giả định, giới hạn và sử dụng AI

- Dữ liệu giả lập. CSV dự kiến có đủ năm cột và mã đơn, mã khách hàng có dữ liệu. Cột tiền trống hoặc giá trị khác định dạng số nguyên được xếp vào `MISSING_AMOUNT` khi đến bước kiểm tra tiền. EDA đếm riêng chuỗi sai định dạng. Nếu cấu trúc dòng hoặc header sai, chương trình báo lỗi cấu trúc.
- Dùng khóa `total` theo đề bài. Với ID JSON bị lặp, lần đầu giữ quyền sử dụng ID, các lần sau trả `INVALID_INPUT`. Nếu thiếu ID, đầu ra dùng `null`. Sai cú pháp hoặc tài liệu cấp cao không phải mảng là lỗi CLI `INVALID_JSON_INPUT` trên stderr với mã thoát 2. Mảng JSON hợp lệ có thể chứa phần tử lỗi và vẫn trả mã thoát 0.
- Bài 1 dùng tỷ giá theo đề. Bài 2 và 3 tính toàn bộ tiền bằng số nguyên VND. Doanh thu đơn không đủ để suy ra lợi nhuận hoặc hiệu quả ngân sách ưu đãi. [Phân tích dữ liệu cần thêm](docs/BAI_1.md#lợi-nhuận-và-ngân-sách-ưu-đãi)
- Dùng OpenAI Codex để đọc yêu cầu, triển khai mã, viết kiểm thử và soạn tài liệu. Đối chiếu dữ liệu gốc bằng SQLite, chạy các bộ kiểm thử Python và xác nhận giao diện bằng Chromium trên Windows.
