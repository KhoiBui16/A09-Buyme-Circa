# Bài 1 · Rà soát doanh thu đơn hàng

**20 đơn hợp lệ, 30 dòng bị loại, doanh thu 9.822.100 VND.** C02 có doanh thu cao nhất với **2.740.000 VND** từ 4 đơn hợp lệ. Kết luận về lợi nhuận và phân bổ ngân sách cần dữ liệu bổ sung. [Đề bài](DE_BAI.md) · [Tóm tắt kết quả](../outputs/summary.json)

## Kiểm tra dữ liệu gốc

`orders.csv` có 50 dòng dữ liệu, 51 dòng tính cả header. Có 45 mã đơn phân biệt và 7 mã khách hàng. Hai giá trị thiếu đều nằm ở `amount`. [Dữ liệu gốc](../data/orders.csv)

| Cột | Ý nghĩa | Giá trị khác nhau có dữ liệu | Ô trống |
|---|---|---:|---:|
| `order_id` | Mã đơn, dùng để phát hiện bản trùng theo thứ tự xuất hiện | 45 | 0 |
| `customer_id` | Mã khách, dùng để tổng hợp doanh thu | 7 | 0 |
| `status` | Trạng thái đơn, so khớp đúng `COMPLETED` | 4 | 0 |
| `amount` | Số tiền theo tiền tệ của dòng | 37 | 2 |
| `currency` | Đơn vị của `amount` | 3 | 0 |

| Phân bố gốc | Số dòng |
|---|---|
| Trạng thái | 28 `COMPLETED`, 8 `PENDING`, 7 `CANCELLED`, 7 `REFUNDED` |
| Tiền tệ | 47 VND, 2 USD, 1 EUR |
| Bất thường ở `amount` | 2 ô trống ở dòng 28 và 31, 1 giá trị âm ở dòng 7, 0 giá trị có dữ liệu sai định dạng số nguyên |
| Giá trị 0 | Cùng đơn O030 ở dòng 4 và 6. Dòng 4 hợp lệ. Dòng 6 bị loại do trùng |

## Quy trình làm sạch

```mermaid
flowchart TD
    A["Đọc 5 cột theo thứ tự CSV, header là dòng 1"] --> B{"order_id đã xuất hiện?"}
    B -->|Có| X1["DUPLICATE"]
    B -->|Chưa| C{"Vừa ghi nhận ID. Trạng thái là COMPLETED?"}
    C -->|Không| X2["STATUS"]
    C -->|Có| D{"Có số tiền nguyên?"}
    D -->|Không| X3["MISSING_AMOUNT"]
    D -->|Có| E{"Số tiền âm?"}
    E -->|Có| X4["NEGATIVE_AMOUNT"]
    E -->|Không| F{"Tiền tệ là VND hoặc USD?"}
    F -->|Không| X5["CURRENCY"]
    F -->|Có| G["Nhân tỷ giá rồi ghi clean.csv"]
    G --> H["Tổng hợp summary.json"]
    X1 --> I["Ghi excluded.csv"]
    X2 --> I
    X3 --> I
    X4 --> I
    X5 --> I
```

| Mã lý do theo thứ tự ưu tiên | Số dòng | Dòng CSV và ví dụ |
|---|---:|---|
| `DUPLICATE` | 5 | O030 4 → 6, O012 28 → 31, O002 19 → 40, O006 13 → 41, O001 35 → 50. Mỗi mũi tên đi từ lần đầu đến bản sao, cả 5 bản sao giống toàn bộ trường. |
| `STATUS` | 22 | 7 `CANCELLED`, 8 `PENDING`, 7 `REFUNDED`. Ví dụ dòng 2, O022, `CANCELLED`. |
| `MISSING_AMOUNT` | 1 | Dòng 28, O012, ô tiền trống. Dòng 31 của cùng đơn đã được xếp vào `DUPLICATE`. |
| `NEGATIVE_AMOUNT` | 1 | Dòng 7, O018, −100 VND. |
| `CURRENCY` | 1 | Dòng 9, O024, 200 EUR. |

Dòng đầu của từng mã được xét tiếp theo các quy tắc kể cả khi chính dòng đó bị loại. Mỗi dòng bị loại có đúng một lý do. Bảng chi tiết liệt kê cả 30 mã đơn và số dòng CSV. [Danh sách dòng loại](../outputs/excluded.csv) · [Hàm nghiệp vụ](../starter.py) · [CLI EDA](../src/eda_orders.py)

## Đối chiếu doanh thu và bản nháp

1. Tổng có 19 đơn VND với 9.100.000 VND và 1 đơn USD, O006 ở dòng 13. Mã nguồn nhân 29 USD với tỷ giá cố định 24.900 VND/USD và ghi 722.100 VND. Đơn O030 ở dòng 4 được giữ với 0 VND.
2. Tổng 22.690.158 trong bản nháp là phép cộng giá trị thô của 22.689.900 VND, 58 USD và 200 EUR. Các đơn vị khác nhau đã bị cộng chung, cộng cả bản sao và các trạng thái ngoài `COMPLETED`. Con số 50 mô tả kích thước dữ liệu gốc, trong khi số đơn hợp lệ là 20. [Báo cáo nháp](../data/report.txt)
3. Đối chiếu số dòng theo phương trình `50 = 20 + 30`. Tính lại tổng `revenue_vnd` theo từng dòng và theo khách hàng, cả hai cùng bằng 9.822.100 VND. Kiểm thử E2E còn đọc CSV bằng SQLite, dùng `ROW_NUMBER()` để giữ lần xuất hiện đầu rồi đối chiếu từng dòng xuất và từng tổng. [CSV đã làm sạch](../outputs/clean.csv) · [Kiểm thử đối chiếu](../tests/e2e/test_cli.py)

| Khách hàng | Đơn hợp lệ | Doanh thu (VND) |
|---|---:|---:|
| C02 | 4 | 2.740.000 |
| C05 | 2 | 1.590.000 |
| C07 | 3 | 1.432.100 |
| C01 | 3 | 1.230.000 |
| C03 | 4 | 1.160.000 |
| C06 | 2 | 1.110.000 |
| C04 | 2 | 560.000 |
| **Tổng** | **20** | **9.822.100** |

## Phân bố và ngoại lệ

Trên 20 đơn hợp lệ, doanh thu từ 0 đến 930.000 VND, trung bình 491.105 VND, trung vị 510.000 VND. Tứ phân vị Q1 và Q3 lần lượt là 327.500 và 713.025 VND. Quy tắc 1,5 IQR tạo hai ngưỡng −250.787,5 và 1.291.312,5 VND. Có **0 ngoại lệ thống kê** ngoài ngưỡng. Số âm, thiếu tiền, EUR và các lỗi nghiệp vụ đã được đếm ở phần chất lượng dữ liệu. Kết quả IQR chỉ dùng để mô tả phân bố.

![Số dòng theo trạng thái và lý do loại, boxplot doanh thu mỗi đơn, doanh thu theo khách](../asserts/orders_eda.png)

Trong biểu đồ, điểm tròn là đơn nằm trong khoảng IQR mở rộng, điểm hình thoi là ngoại lệ. CSV smoke có cả đơn 0 VND và đơn 900000 VND nằm ngoài khoảng. Cả hai vẫn hợp lệ theo quy tắc làm sạch. [CSV smoke](../data/smoke/orders.csv)

## Chạy lại và quản lý tệp đầu ra

`python starter.py --audit data/orders.csv --output-dir verify-a09` tạo ba tệp kết quả bằng Python chuẩn. Có thể chép riêng [starter.py](../starter.py) và CSV để chạy. Thêm `--preview` để in tóm tắt hoặc `--overwrite` để cập nhật tệp đích đã có.

`python -m src.eda_orders --output-dir verify-eda` tạo thêm ảnh và in thống kê phân bố. CLI EDA và Streamlit cùng dùng quy tắc trong starter. [Hướng dẫn dùng YAML để thử thay đổi](../README.md#thử-thay-đổi-cấu-hình)

### Kiểm tra tự động kết quả xuất

Từ gốc repo, sau khi cài thư viện kiểm thử theo README, chạy hai ca đối chiếu Bài 1.

```bash
python -m pytest -q tests/e2e/test_cli.py -k "standalone_exports_all_three_audit_files or csv_export_matches_independent_sqlite_audit"
```

Ca đầu chép riêng `starter.py` và CSV vào thư mục tạm rồi so ba tệp xuất với bản nộp trong `outputs/`. Ca thứ hai tính lại bằng SQLite và đối chiếu từng dòng hợp lệ, từng dòng bị loại cùng chỉ số và lý do, và doanh thu theo khách hàng. Hai ca tạo kết quả trong thư mục tạm.

## Lợi nhuận và ngân sách ưu đãi

C02 dẫn đầu về doanh thu trong mẫu. Để tính lợi nhuận theo đơn và khách hàng, cần giá vốn theo SKU, số lượng, chiết khấu thực tế, phí vận chuyển và trợ giá, phí thanh toán, giá trị hoàn trả và cách phân bổ chi phí chung nếu dùng lợi nhuận ròng.

Để phân bổ ngân sách ưu đãi, cần mục tiêu và giới hạn ngân sách, lịch sử cấp và dùng ưu đãi, chi phí từng ưu đãi, phân khúc khách hàng và bằng chứng về doanh thu hoặc lợi nhuận tăng thêm. Ví dụ, thử nghiệm có nhóm đối chứng có thể đo lợi nhuận tăng thêm trên mỗi VND ưu đãi. Dữ liệu hiện có chỉ đủ để xếp hạng doanh thu theo quy tắc của đề.
