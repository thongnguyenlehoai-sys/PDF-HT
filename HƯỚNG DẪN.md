# PDF-HT

Ứng dụng đọc, sửa, ghép và in PDF cho macOS và Windows. Trên máy này đã cài tại **/Applications/PDF-HT.app**.

## Dùng nhanh
| Việc | Cách làm |
|---|---|
| Sửa chữ trên PDF | Phím **E** → nháy đúp vào chữ → gõ → **Xong** (hoặc bấm ra ngoài). Công thức được giữ nguyên |
| Sửa một kí hiệu trong công thức | Phím **E** → nháy đúp đúng vào công thức |
| Di chuyển, co giãn chữ/ảnh/hình | Phím **E** → bấm chọn → kéo, hoặc kéo ô vuông |
| Tìm / Thay cả tệp | **⌘F** / **⌥⌘F** |
| Ghép, tách, cắt lề, đánh số | Thẻ **Công cụ trang** |
| Word, Excel, PowerPoint → PDF; PDF → Word | Thẻ **Chuyển đổi** |
| In nhiều trang/tờ, sách gấp, hai mặt | **⌘P**; khổ giấy và lề ở nút *Thiết lập trang…* |
| Chụp một vùng rồi dán sang Word, Zalo | **⇧⌘X** hoặc *Trang chủ → Chụp vùng*, kéo quanh chỗ cần lấy, sang kia bấm **⌘V** |
| Kẻ ô ly, dòng chấm để viết, sửa bài | *Vẽ & Chú thích → Ô viết* (hoặc *Dạy học*, ⇧⌘K): kéo khung, hoặc bấm một cái vào chỗ trống; kẻ xong viết ngay. Tẩy nét không mất ô; chuột phải lên ô để đổi cỡ, màu, xoá |
| Đồng hồ đếm ngược giờ, phút, giây | *Dạy học → Đồng hồ*; đóng bảng hay thu nhỏ cửa sổ vẫn chạy |
| Con dấu, chữ kí tay, lời chú, đo độ dài | Thẻ **Vẽ & Chú thích** |
| Hình mờ, đầu/chân trang, đổi khổ giấy, lưới trang | Thẻ **Công cụ trang** |
| Điền mẫu, tạo phiếu cho học sinh điền, gộp phiếu ra Excel | Thẻ **Biểu mẫu** |
| PDF → Excel, PowerPoint, trang web | Thẻ **Chuyển đổi** |
| Che thông tin riêng, mật khẩu, kí số | Thẻ **Bảo vệ** |
| Nhận dạng chữ bản scan (OCR), so sánh, đọc to, hàng loạt | Thẻ **Tiện ích** |
| Mở theo thẻ hay mỗi tệp một cửa sổ | Thẻ **Trang chủ** → **Cửa sổ**; kéo thẻ ra ngoài để tách |
| Trình chiếu kèm thanh bút | **F11** (hoặc fn+F11, ⌃⌘F) |
| Lời cảm ơn, mã QR ủng hộ tác giả | Thẻ **Trợ giúp** → *Ủng hộ ly cà phê* (ảnh mã: `assets/ung-ho.png`) |
| Menu chuột phải trong Finder | Thẻ **Trợ giúp** → *Cài menu chuột phải* |

## Đóng gói lại sau khi sửa mã nguồn
```bash
./dong_goi.sh
```
Tạo tệp cài `.dmg` để gửi cho máy Mac khác (chip Apple, macOS 13 trở lên); kết quả nằm trong thư mục **Bộ cài**:
```bash
./tao_bo_cai.sh
```
Mã nguồn ở `src/pdfht`; phần khác nhau giữa Mac và Windows nằm trong `src/pdfht/nen.py`. Môi trường dựng ở `~/.pdfht` (để ngoài Desktop vì iCloud làm hỏng chữ kí ứng dụng).

## Phát hành bản mới (Mac + Windows, máy người dùng tự cập nhật)
1. Tăng `VERSION` trong `src/pdfht/phienban.py` (ví dụ `1.2` → `1.3`).
2. Ghi điểm mới vào `GHI CHÚ PHÁT HÀNH.md`.
3. Chạy:
```bash
./phat_hanh.sh
```
Lệnh này làm bộ cài Mac rồi đưa lên GitHub. GitHub tự đóng gói và kiểm tra bản Windows (`.github/workflows/phat-hanh.yml`, khoảng 15 phút). Sau đó PDF-HT trên các máy sẽ tự báo có bản mới (Trợ giúp → *Kiểm tra cập nhật*).

## Bản Android
Mã nguồn ở `di-dong/`, số phiên bản ở `di-dong/PHIENBAN`. Đóng gói: `di-dong/dong_goi_apk.sh` → `Bộ cài/PDF-HT-Android-….apk`; `phat_hanh.sh` tự đính kèm tệp này. Khoá kí nằm ngoài kho mã, mất khoá là không ra bản cài đè được.

## Giấy phép
PDF-HT dùng MuPDF/PyMuPDF (AGPL-3.0). Dùng riêng thì thoải mái; nếu phát hành cho người khác thì phải kèm mã nguồn.
