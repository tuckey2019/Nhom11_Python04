# HƯỚNG DẪN CÀI ĐẶT VÀ SỬ DỤNG SMART PARKING SYSTEM
**Đồ án môn học: Hệ thống Quản lý Bãi Đỗ Xe Thông Minh (AI & Cảm biến 2D)**

---

## I. YÊU CẦU HỆ THỐNG
- **Hệ điều hành:** Windows 10 / 11 (độ phân giải tối thiểu `1000x600`, khuyến nghị từ `1280x720`).
- **Bản đóng gói `.exe`:** Chạy trực tiếp, không cần cài Python.
- **Chạy từ mã nguồn:** Python 3.10 trở lên (khuyến nghị 3.11 / 3.12), có sẵn `tkinter`.

---

## II. CÀI ĐẶT & KHỞI CHẠY

### Cách 1: Chạy file đóng gói (.exe)
1. Giải nén `SmartParkingSystem_Release.zip` hoặc mở thư mục `dist_release\SmartParkingSystem\`.
2. Giữ nguyên cấu trúc thư mục đi kèm (`_internal`, `data`, `config.py`, các file `.json`, `.md`).
3. Nhấp đúp **`SmartParkingSystem.exe`** để khởi động.

### Cách 2: Chạy từ mã nguồn Python
1. Mở Terminal / PowerShell tại thư mục gốc dự án.
2. Cài đặt thư viện phụ thuộc:
   ```bash
   pip install -r requirements.txt
   ```
   *(Thư viện chính: `requests`, `beautifulsoup4`, `cryptography`, `qrcode`, `pillow`).*
3. Khởi chạy chương trình:
   ```bash
   python main.py
   ```
4. *(Tùy chọn)* Đóng gói lại `.exe` và `.zip`:
   ```bash
   python build_exe.py
   ```

---

## III. TÀI KHOẢN ĐĂNG NHẬP
Dữ liệu lưu trong `users.json` (mật khẩu băm `SHA-256`):

| Tài khoản | Mật khẩu | Vai trò | Quyền hạn |
|:---|:---:|:---|:---|
| **`admin`** | `123` | **Admin Tổng** | Toàn quyền: Điều phối xe, Vé tháng, Quản lý NV, Chốt ca Doanh thu (AES), Xuất & Đối soát CSV (HMAC), Lịch sử báo cáo. |
| **`nv123` / `nv234` / `123`** | `123` | **Nhân viên (Staff)** | Check-in/out, Xử lý hàng chờ cảm biến, Vé tháng, Đổi biển số, Tìm xe, Bàn giao ca (Xuất CSV). |

*(Nếu quên mật khẩu Staff, nhập tên tài khoản ở màn hình đăng nhập và bấm **"Quên mật khẩu?"** để gửi yêu cầu về Admin đặt lại).*

---

## IV. HƯỚNG DẪN SỬ DỤNG CHÍNH

### 1. Giao diện tổng quan
- **Menu `Trợ giúp` (góc trên trái):** Mở nhanh **Danh sách phím tắt (`F2`)** và **Hướng dẫn sử dụng (`F1`)**.
- **Thanh công cụ:** Chọn **Ca trực**, chuyển **3 Khu vực** (`Ngoài Sân`, `Nhà Tầng`, `Tầng Hầm`), ô **Tìm BS** (`Ctrl+F` rồi nhấn `Enter`), **Tỷ Giá**, **`Cảm biến(X)`**, **`Báo cáo(X)`**, **Thoát**.
- **Sơ đồ 2D (200 ô / 10 phân khu):**
  - Màu loại ô trống: `[XM-TK 3k]`, `[XM-TC 5k]`, `[CHUẨN]`, `[VIP +20%]`,...
  - **Vàng nhạt (`[VÀO Xs]`):** Xe đang chạy vào vị trí (cảm biến quét 6 giây).
  - **Đỏ (`#EF9A9A`):** Xe đã đỗ ổn định đúng ô.
  - **Cam / Viền đỏ (`[->S?]`, `[SAI->S?]`, `[CẢM BIẾN]`):** Xe đỗ sai vị trí, hệ thống khóa kép 2 ô chờ xác nhận.
- **Bảng Lịch sử dưới cùng:** Cập nhật màu trạng thái trực tiếp (`ĐANG VÀO BÃI...`, `VÀO CHỖ THÀNH CÔNG`, `ĐỖ SAI Ô`, `SAI BÃI`). Nhấp đúp để mở Hàng chờ cảm biến.

### 2. Cho xe vào bãi liên tục (AI & Thủ công)
1. Nhập biển số xe (hoặc bấm **`Giả lập quét thẻ`** / **`Ctrl+G`** để sinh nhanh biển số & kích thước).
2. Bấm **`1. Quét AI & Xếp chỗ`** (`Ctrl+Enter`) để AI KNN tự chọn ô tối ưu, hoặc click trực tiếp vào ô trống trên sơ đồ để xếp thủ công.
3. Xe đi vào hàng chờ cảm biến ngầm không khóa màn hình, có thể thao tác liên tiếp nhiều xe.

### 3. Giám sát Hàng chờ cảm biến & Xử lý đỗ sai
- Mở bằng nút **`Cảm biến(X)`** (`Ctrl+B`).
- Hết 6s mô phỏng (`~2-3 phút thực tế`): đúng ô tự chuyển **Đỏ**; sai vị trí bật nút đỏ **`Sai chỗ(X)`**.
- Có thể chọn **`Chế độ cảm biến`** (`Ngẫu nhiên`, `Đúng ô`, `Sai ô`, `Sai bãi`, **`Chiếm ô xe đang vào`**) và bấm **`Quét xong ngay (0s)`** khi cần demo nhanh.
- Bấm **`Cập nhật dòng chọn`** hoặc **`Cập nhật TẤT CẢ`** để đồng bộ sơ đồ sang vị trí thực tế (tự tái điều phối nếu đụng xe vào sau). Nhấp đúp 1 dòng hoặc bấm **`Quan sát 2 cột`** để xem chi tiết từng xe.

### 4. Vé tháng, Đổi biển số & Thu phí cổng ra
- **`2. Vé tháng` (`Ctrl+M`):** Cấp mới / gia hạn 30 ngày / hủy thẻ. Xe vé tháng hợp lệ miễn phí `0 đ`.
- **`3. Đổi biển số` (`Ctrl+U`):** Hoặc click vào ô đã đỗ -> **Chỉnh sửa**.
- **`4. Thu phí & Xuất bãi` (`Ctrl+K`):** Quét thẻ / giả lập ANPR, kiểm tra cước phí & ưu đãi thời tiết, quy đổi ngoại tệ, tạo mã **VietQR** và xác nhận cho xe ra.

### 5. Bàn giao ca CSV, Chốt ca & Đối soát HMAC
- **`Bàn giao ca (Xuất CSV)` / `Xuất Báo Cáo`:** Tạo file `.csv` (`utf-8-sig`) kèm `Mã Báo Cáo` và chữ ký **`HMAC-SHA256`**, bật thông báo ở **`Báo cáo(X)`** (`Ctrl+R`).
- **`Chốt ca Doanh thu` (Admin):** Giải mã `fee_encrypted` (AES) đối chiếu sai lệch doanh thu.
- **`Đối soát File CSV` (Admin):** Kiểm tra chữ ký `HMAC-SHA256` và từng giao dịch trong file CSV để phát hiện chỉnh sửa dữ liệu.
