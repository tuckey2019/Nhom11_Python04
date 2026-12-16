# Smart Parking System — Hệ thống Quản lý Bãi Đỗ Xe Thông Minh

Đồ án môn học Lập trình Python (Đề tài 18: Ứng dụng quản lý bãi đỗ xe bằng Tkinter, Canvas 2D, OOP, AI KNN, mã hóa AES/HMAC và VietQR).

## Cấu trúc dự án

- `main.py`: Màn hình đăng nhập, kiểm tra Caps Lock và khởi chạy hệ thống.
- `config.py`: Cấu hình đường dẫn dữ liệu động, phân quyền, VietQR và chính sách ưu đãi thời tiết.
- `models/`: Các lớp đối tượng (`Vehicle`, `MiniCar`, `StandardCar`, `LargeCar`, `LuxuryCar`, `Motorbike`, `ParkingSlot`, `ParkingZone`).
- `managers/`: Nghiệp vụ điều phối 200 ô đỗ, hàng chờ cảm biến, tính phí, vé tháng, chốt ca Z-Report và đối soát CSV HMAC (`parking_manager.py`).
- `ai_core/`: Thu thập dữ liệu kích thước xe (`crawler.py`) và mô hình KNN phân loại xe (`knn_classifier.py`).
- `utils/`: Bảo mật SHA-256 / AES / HMAC (`security.py`), xác thực OTP / Tỷ giá / Thời tiết / VietQR (`extensions.py`), sao lưu JSON (`json_handler.py`), tài liệu & phím tắt (`help_docs.py`).
- `gui/`: Giao diện chính Tkinter Canvas 2D, Treeview lịch sử, Hàng chờ cảm biến và các hộp thoại chức năng (`main_window.py`).
- `sample_data/`: Dữ liệu JSON/CSV mẫu phục vụ kiểm thử và đối soát.
- `build_exe.py`: Script đóng gói thành ứng dụng `.exe` độc lập bằng PyInstaller.

## Cài đặt và chạy chương trình

```bash
pip install -r requirements.txt
python main.py
```

- Tài khoản Admin: `admin` / Mật khẩu: `123` (Mã PIN chốt ca: `9999`)
- Tài khoản Nhân viên: `nv123` (hoặc `nv234`, `123`) / Mật khẩu: `123`
- Xem chi tiết phím tắt (`F2`) và hướng dẫn đầy đủ (`F1`) trong menu **Trợ giúp** của phần mềm hoặc file `HUONG_DAN_CAI_DAT_VA_SU_DUNG.md`.

## Phân công thành viên (4 phần đẩy lên GitHub)

1. **Thành viên 1 (Nhóm trưởng):** Kiến trúc nền, cấu hình, đăng nhập, mô hình OOP (`config.py`, `main.py`, `models/`, `build_exe.py`).
2. **Thành viên 2:** Nghiệp vụ quản lý bãi đỗ, thu phí, vé tháng, chốt ca và sao lưu JSON (`managers/`, `utils/json_handler.py`, dữ liệu bãi).
3. **Thành viên 3:** AI KNN phân loại xe, mã hóa bảo mật AES/HMAC, OTP Email, tỷ giá, thời tiết và VietQR (`ai_core/`, `utils/security.py`, `utils/extensions.py`).
4. **Thành viên 4:** Giao diện Canvas 2D 200 ô, Treeview, menu Trợ giúp/Phím tắt, tài liệu hướng dẫn và bộ dữ liệu mẫu (`gui/`, `utils/help_docs.py`, `.md`, `sample_data/`).
