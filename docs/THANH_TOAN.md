# Hợp đồng và kiểm thử thanh toán

Cả hai phiên bản dùng [starter.py](../starter.py) và tính tiền bằng số nguyên VND. CLI đọc một mảng JSON UTF-8 từ tệp hoặc stdin. Phiên bản mặc định là v1, còn `--version v2` bật điều kiện `eligible`. [Đề bài](DE_BAI.md)

```bash
python starter.py data/sample_v1.json
python starter.py --version v2 data/sample_v2.json
python starter.py --version v2 data/smoke/v2.txt
```

## Đầu vào và kết quả

| Trường | Bài 2 · v1 | Bài 3 · v2 |
|---|---|---|
| `id` | Chuỗi duy nhất trong mảng | Như v1 |
| `subtotal`, `shipping` | Số nguyên từ 0 đến 1000000000, tính cả hai đầu mút | Như v1 |
| `eligible` | Trường dư được bỏ qua | Số nguyên bắt buộc từ 0 đến `subtotal` |

Boolean, chuỗi số, `null`, số thập phân và trường bắt buộc bị thiếu đều làm phần tử không hợp lệ. Nếu `id` lặp, lần xuất hiện đầu tiên giữ mã, các lần sau trả lỗi. Mảng đầu ra giữ thứ tự đầu vào. Lỗi của một đơn chỉ sinh `id` và `error: "INVALID_INPUT"` cho đơn đó. Khi thiếu `id`, kết quả lỗi dùng `id: null`. Tệp sai cú pháp JSON hoặc có giá trị cấp cao khác mảng trả mã thoát 2 và ghi lỗi lên stderr.

Kết quả hợp lệ gồm `id`, `automatic_discount`, `voucher_discount`, `shipping` và `total`. Trường `shipping` là phí sau ưu đãi. `voucher_discount` luôn bằng 0. Cơ sở tính giảm là `subtotal` ở v1 và `eligible` ở v2. Khi cơ sở lớn hơn 580000, khoản giảm bằng `min(base * 12 // 100, 110000)`. Cả hai phiên bản miễn phí giao hàng khi `subtotal >= 1170000` và tính tổng theo toàn bộ `subtotal`.

## Ví dụ v2 có cả đơn lỗi và đơn hợp lệ

```json
[
  {"id": "A", "subtotal": 1170000, "shipping": 30000, "eligible": true},
  {"id": "B", "subtotal": 1170000, "shipping": 30000, "eligible": 580001}
]
```

Kết quả khi truyền mảng trên vào v2.

```json
[
  {"id": "A", "error": "INVALID_INPUT"},
  {"id": "B", "automatic_discount": 69600, "voucher_discount": 0, "shipping": 0, "total": 1100400}
]
```

## Các mốc đối chiếu

Mỗi ca dưới đây dùng phí giao hàng đầu vào 30000 VND.

| Phiên bản | Subtotal | Eligible | Giảm tự động | Phí sau ưu đãi | Tổng |
|---|---:|---:|---:|---:|---:|
| v1 | 580000 | — | 0 | 30000 | 610000 |
| v1 | 580001 | — | 69600 | 30000 | 540401 |
| v1 | 916666 | — | 109999 | 30000 | 836667 |
| v1 | 916667 | — | 110000 | 30000 | 836667 |
| v1 | 1169999 | — | 110000 | 30000 | 1089999 |
| v1 | 1170000 | — | 110000 | 0 | 1060000 |
| v2 | 1170000 | 0 | 0 | 0 | 1170000 |
| v2 | 1170000 | 1170000 | 110000 | 0 | 1060000 |

Hai mẫu gốc có cùng tổng 30000, 30001 và 609999 VND. Bộ kiểm thử còn so sánh toàn bộ kết quả v1 và v2 khi `eligible = subtotal` với 33 tổ hợp ở các biên. Kiểm thử CLI chép riêng `starter.py` sang thư mục tạm để xác nhận cả hai phiên bản chạy qua tệp và stdin bằng thư viện chuẩn. [Mẫu v1](../data/sample_v1.json) · [Mẫu v2](../data/sample_v2.json) · [Kiểm thử hàm](../tests/unit/test_payment.py) · [Kiểm thử CLI](../tests/e2e/test_cli.py)
