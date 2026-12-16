# DANH SÁCH PHÍM TẮT HỆ THỐNG SMART PARKING SYSTEM

Tài liệu này được đồng bộ trực tiếp với bộ phím tắt đang hoạt động trong phần mềm (Menu `Trợ giúp` -> `Danh sách phím tắt`).
Các tổ hợp phím `Ctrl + chữ` hoạt động ổn định cả khi đang bật hoặc tắt `Caps Lock` và không xung đột với bộ gõ tiếng Việt.

## 1. Bảng phím tắt toàn cục trên màn hình chính

| Phím tắt | Nhóm | Chức năng thực tế trên app | Mô tả chi tiết |
|:---|:---|:---|:---|
| **`F1`** | Trợ giúp & Cửa sổ | **Mở Hướng dẫn sử dụng** | Mở tài liệu hướng dẫn cài đặt, vận hành và quy trình xử lý của hệ thống. |
| **`F2`** | Trợ giúp & Cửa sổ | **Mở Danh sách phím tắt** | Hiển thị nhanh bảng toàn bộ phím tắt đang hoạt động trong phần mềm. |
| **`Ctrl + Enter`** | Điều phối vào/ra | **1. Quét AI & Xếp chỗ** | Phân loại xe bằng AI KNN và tự động xếp ô sau khi nhập biển số. |
| **`Ctrl + G`** | Điều phối vào/ra | **Giả lập quét thẻ** | Sinh ngẫu nhiên biển số và kích thước xe để mô phỏng quét thẻ nhanh. |
| **`Ctrl + B`** | Điều phối vào/ra | **Mở Hàng chờ cảm biến** | Mở cửa sổ theo dõi xe đang vào hoặc cập nhật xe đỗ sai vị trí. |
| **`Ctrl + K`** | Điều phối vào/ra | **4. Thu phí & Xuất bãi** | Mở cổng thu phí ANPR, tính tiền, tạo VietQR và xác nhận xe ra. |
| **`Ctrl + F`** | Tra cứu & Quản lý | **Tìm biển số nhanh** | Đưa con trỏ lên ô Tìm BS (gõ biển số rồi nhấn Enter để tìm). |
| **`Ctrl + M`** | Tra cứu & Quản lý | **2. Vé tháng** | Mở cửa sổ đăng ký mới, gia hạn 30 ngày hoặc hủy vé tháng. |
| **`Ctrl + U`** | Tra cứu & Quản lý | **3. Đổi biển số** | Mở cửa sổ cập nhật biển số xe đang đỗ theo mã ô. |
| **`Ctrl + R`** | Tra cứu & Quản lý | **Lịch sử Báo cáo** | Mở nhật ký báo cáo CSV đã xuất và đối soát chữ ký HMAC. |
| **`Ctrl + 1`** | Chuyển nhanh khu vực 2D | **Xem khu Ngoài Sân** | Chuyển sơ đồ 2D sang khu vực Ngoài Sân (Sân Xe Máy SA & Sân Ô Tô SB). |
| **`Ctrl + 2`** | Chuyển nhanh khu vực 2D | **Xem khu Nhà Tầng** | Chuyển sơ đồ 2D sang khu vực Nhà Tầng (Tầng 1..5 dành cho Xe Máy). |
| **`Ctrl + 3`** | Chuyển nhanh khu vực 2D | **Xem khu Tầng Hầm** | Chuyển sơ đồ 2D sang khu vực Tầng Hầm (Hầm Ô Tô B1..B3 & ô VIP). |
| **`Esc`** | Trợ giúp & Cửa sổ | **Đóng cửa sổ phụ** | Đóng nhanh cửa sổ Hướng dẫn, Phím tắt hoặc Hàng chờ cảm biến đang mở. |

## 2. Phím tắt ngữ cảnh & Thao tác nhanh

| Thao tác | Tác dụng |
|:---|:---|
| **`Enter (trong ô Tìm BS)`** | Thực hiện Tìm xe thất lạc ngay khi đang nhập biển số ở thanh công cụ. |
| **`Nhấp đúp bảng Lịch sử dưới cùng`** | Mở nhanh cửa sổ Hàng chờ cảm biến & Thống kê xe vào bãi. |
| **`Ctrl + C / Ctrl + V / Ctrl + X / Ctrl + A`** | Sao chép, dán, cắt, chọn toàn bộ biển số bình thường trong các ô nhập liệu. |

## 3. Lưu ý an toàn
- Các phím tắt toàn cục sẽ **tạm khóa tự động** khi bạn đang mở hộp thoại khóa màn hình (ví dụ: Trạm thu phí, Đổi biển số, Chốt ca Admin) để tránh bấm nhầm thao tác ở cửa sổ phía sau.
- Các phím soạn thảo tiêu chuẩn (`Ctrl+C`, `Ctrl+V`, `Ctrl+X`, `Ctrl+A`) luôn hoạt động bình thường trong mọi ô nhập biển số và tìm kiếm.
