# DỮ LIỆU MẪU JSON / CSV & HƯỚNG DẪN TẠO LẠI DỮ LIỆU

Thư mục này chứa bộ dữ liệu mẫu chuẩn phục vụ kiểm thử và đối soát khi chấm bài:

## 1. Danh sách các file dữ liệu mẫu
1. **`BaoCao_CaTruc_Mau.csv`**: Báo cáo chốt ca trực định dạng UTF-8 BOM (`utf-8-sig`, mở trực tiếp bằng Excel) kèm mã báo cáo `BC-20261214-SANG-1080` và chữ ký số `HMAC-SHA256` ở cuối file. Có thể dùng trực tiếp chức năng **`Đối soát File CSV`** (tài khoản `admin`) để kiểm tra tính toàn vẹn.
2. **`car_dataset_mau.json`**: Tập dữ liệu kích thước các dòng xe (`length`, `width`, `label`) phục vụ huấn luyện và phân loại KNN (`data/car_dataset.json`).
3. **`users_mau.json`**: Dữ liệu tài khoản đăng nhập băm `SHA-256` (`admin`, `nv123`, `nv234`, `123` — mật khẩu mặc định `123`).
4. **`monthly_passes_mau.json`**: Danh sách thẻ vé tháng 30 ngày (`monthly_passes.json`).
5. **`slots_state_mau.json`**: Trạng thái 200 ô đỗ thuộc 10 phân khu (`slots_state.json`).
6. **`financial_records_mau.json`**: Lịch sử giao dịch thu phí có `fee_raw` và `fee_encrypted` mã hóa AES Fernet bằng `data/secret.key`.

## 2. Hướng dẫn tạo lại dữ liệu sạch từ đầu
- **Tạo lại `data/car_dataset.json`:** Gọi `CarDataCrawler().crawl_data()` trong `ai_core/crawler.py`.
- **Tạo lại tài khoản mặc định (`users.json`):** Xóa `users.json` và chạy `python main.py`, `AuthManager._init_users()` (`utils/extensions.py`) tự tạo `admin / 123` và `staff / 123`.
- **Reset 200 ô đỗ về trống 100% (`slots_state.json`):** Xóa `slots_state.json` (hoặc gọi `ParkingManager()._initialize_slots()` rồi `save_state()`).
- **Tạo lại vé tháng mẫu (`monthly_passes.json`):** Xóa `monthly_passes.json` và khởi chạy phần mềm, `ParkingManager.load_monthly_passes()` tự sinh 2 vé mẫu hạn 30 ngày.
- **Tạo lại dữ liệu doanh thu & CSV có chữ ký HMAC:** Đăng nhập app -> Check-in / Thu phí xuất bãi 1 vài xe mẫu -> Bấm **`Xuất Báo Cáo`** hoặc **`Bàn giao ca (Xuất CSV)`** để sinh file `.csv` mới nhất khớp khóa `data/secret.key`.
