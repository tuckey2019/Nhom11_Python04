import os
import sys

# Bảng định nghĩa PHÍM TẮT DUY NHẤT (Single Source of Truth):
# Vừa dùng để đăng ký phím tắt thật trên SmartParkingApp, vừa dùng để hiển thị trong cửa sổ Trợ giúp và xuất ra file DANH_SACH_PHIM_TAT.md.
SHORTCUT_SPECS = [
    {
        "keysym": "f1",
        "keycode": 112,
        "ctrl": False,
        "key_label": "F1",
        "group": "Trợ giúp & Cửa sổ",
        "action_name": "Mở Hướng dẫn sử dụng",
        "description": "Mở tài liệu hướng dẫn cài đặt, vận hành và quy trình xử lý của hệ thống.",
        "handler": "open_user_guide_window",
        "args": (),
    },
    {
        "keysym": "f2",
        "keycode": 113,
        "ctrl": False,
        "key_label": "F2",
        "group": "Trợ giúp & Cửa sổ",
        "action_name": "Mở Danh sách phím tắt",
        "description": "Hiển thị nhanh bảng toàn bộ phím tắt đang hoạt động trong phần mềm.",
        "handler": "open_shortcuts_window",
        "args": (),
    },
    {
        "keysym": "return",
        "keycode": 13,
        "ctrl": True,
        "key_label": "Ctrl + Enter",
        "group": "Điều phối vào/ra",
        "action_name": "1. Quét AI & Xếp chỗ",
        "description": "Phân loại xe bằng AI KNN và tự động xếp ô sau khi nhập biển số.",
        "handler": "handle_checkin",
        "args": (),
    },
    {
        "keysym": "g",
        "keycode": 71,
        "ctrl": True,
        "key_label": "Ctrl + G",
        "group": "Điều phối vào/ra",
        "action_name": "Giả lập quét thẻ",
        "description": "Sinh ngẫu nhiên biển số và kích thước xe để mô phỏng quét thẻ nhanh.",
        "handler": "simulate_sensor",
        "args": (),
    },
    {
        "keysym": "b",
        "keycode": 66,
        "ctrl": True,
        "key_label": "Ctrl + B",
        "group": "Điều phối vào/ra",
        "action_name": "Mở Hàng chờ cảm biến",
        "description": "Mở cửa sổ theo dõi xe đang vào hoặc cập nhật xe đỗ sai vị trí.",
        "handler": "open_sensor_queue_window",
        "args": (),
    },
    {
        "keysym": "k",
        "keycode": 75,
        "ctrl": True,
        "key_label": "Ctrl + K",
        "group": "Điều phối vào/ra",
        "action_name": "4. Thu phí & Xuất bãi",
        "description": "Mở cổng thu phí ANPR, tính tiền, tạo VietQR và xác nhận xe ra.",
        "handler": "handle_checkout",
        "args": (),
    },
    {
        "keysym": "f",
        "keycode": 70,
        "ctrl": True,
        "key_label": "Ctrl + F",
        "group": "Tra cứu & Quản lý",
        "action_name": "Tìm biển số nhanh",
        "description": "Đưa con trỏ lên ô Tìm BS (gõ biển số rồi nhấn Enter để tìm).",
        "handler": "_focus_search_box",
        "args": (),
    },
    {
        "keysym": "m",
        "keycode": 77,
        "ctrl": True,
        "key_label": "Ctrl + M",
        "group": "Tra cứu & Quản lý",
        "action_name": "2. Vé tháng",
        "description": "Mở cửa sổ đăng ký mới, gia hạn 30 ngày hoặc hủy vé tháng.",
        "handler": "register_monthly",
        "args": (),
    },
    {
        "keysym": "u",
        "keycode": 85,
        "ctrl": True,
        "key_label": "Ctrl + U",
        "group": "Tra cứu & Quản lý",
        "action_name": "3. Đổi biển số",
        "description": "Mở cửa sổ cập nhật biển số xe đang đỗ theo mã ô.",
        "handler": "update_license_plate",
        "args": (),
    },
    {
        "keysym": "r",
        "keycode": 82,
        "ctrl": True,
        "key_label": "Ctrl + R",
        "group": "Tra cứu & Quản lý",
        "action_name": "Lịch sử Báo cáo",
        "description": "Mở nhật ký báo cáo CSV đã xuất và đối soát chữ ký HMAC.",
        "handler": "open_shift_reports_history",
        "args": (),
    },
    {
        "keysym": "1",
        "keycode": 49,
        "ctrl": True,
        "key_label": "Ctrl + 1",
        "group": "Chuyển nhanh khu vực 2D",
        "action_name": "Xem khu Ngoài Sân",
        "description": "Chuyển sơ đồ 2D sang khu vực Ngoài Sân (Sân Xe Máy SA & Sân Ô Tô SB).",
        "handler": "select_category",
        "args": ("Ngoai San",),
    },
    {
        "keysym": "2",
        "keycode": 50,
        "ctrl": True,
        "key_label": "Ctrl + 2",
        "group": "Chuyển nhanh khu vực 2D",
        "action_name": "Xem khu Nhà Tầng",
        "description": "Chuyển sơ đồ 2D sang khu vực Nhà Tầng (Tầng 1..5 dành cho Xe Máy).",
        "handler": "select_category",
        "args": ("Nha Tang",),
    },
    {
        "keysym": "3",
        "keycode": 51,
        "ctrl": True,
        "key_label": "Ctrl + 3",
        "group": "Chuyển nhanh khu vực 2D",
        "action_name": "Xem khu Tầng Hầm",
        "description": "Chuyển sơ đồ 2D sang khu vực Tầng Hầm (Hầm Ô Tô B1..B3 & ô VIP).",
        "handler": "select_category",
        "args": ("Tang Ham",),
    },
    {
        "keysym": "escape",
        "keycode": 27,
        "ctrl": False,
        "key_label": "Esc",
        "group": "Trợ giúp & Cửa sổ",
        "action_name": "Đóng cửa sổ phụ",
        "description": "Đóng nhanh cửa sổ Hướng dẫn, Phím tắt hoặc Hàng chờ cảm biến đang mở.",
        "handler": "_handle_escape_shortcut",
        "args": (),
    },
]

CONTEXT_SHORTCUT_NOTES = [
    ("Enter (trong ô Tìm BS)", "Thực hiện Tìm xe thất lạc ngay khi đang nhập biển số ở thanh công cụ."),
    ("Nhấp đúp bảng Lịch sử dưới cùng", "Mở nhanh cửa sổ Hàng chờ cảm biến & Thống kê xe vào bãi."),
    ("Ctrl + C / Ctrl + V / Ctrl + X / Ctrl + A", "Sao chép, dán, cắt, chọn toàn bộ biển số bình thường trong các ô nhập liệu."),
]


def get_doc_file_path(filename: str) -> str:
    """Tìm đường dẫn tới tệp tài liệu ở cả chế độ chạy mã nguồn và chế độ đóng gói PyInstaller."""
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(os.path.join(os.path.dirname(sys.executable), filename))
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(os.path.join(meipass, filename))
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidates.append(os.path.join(project_root, filename))
    candidates.append(os.path.abspath(filename))

    for p in candidates:
        if os.path.isfile(p):
            return p
    return candidates[0]


def generate_shortcuts_markdown() -> str:
    """Sinh nội dung Markdown chuẩn của tệp DANH_SACH_PHIM_TAT.md trực tiếp từ SHORTCUT_SPECS."""
    lines = [
        "# DANH SÁCH PHÍM TẮT HỆ THỐNG SMART PARKING SYSTEM",
        "",
        "Tài liệu này được đồng bộ trực tiếp với bộ phím tắt đang hoạt động trong phần mềm (Menu `Trợ giúp` -> `Danh sách phím tắt`).",
        "Các tổ hợp phím `Ctrl + chữ` hoạt động ổn định cả khi đang bật hoặc tắt `Caps Lock` và không xung đột với bộ gõ tiếng Việt.",
        "",
        "## 1. Bảng phím tắt toàn cục trên màn hình chính",
        "",
        "| Phím tắt | Nhóm | Chức năng thực tế trên app | Mô tả chi tiết |",
        "|:---|:---|:---|:---|",
    ]
    for spec in SHORTCUT_SPECS:
        lines.append(
            f"| **`{spec['key_label']}`** | {spec['group']} | **{spec['action_name']}** | {spec['description']} |"
        )

    lines.extend([
        "",
        "## 2. Phím tắt ngữ cảnh & Thao tác nhanh",
        "",
        "| Thao tác | Tác dụng |",
        "|:---|:---|",
    ])
    for op, desc in CONTEXT_SHORTCUT_NOTES:
        lines.append(f"| **`{op}`** | {desc} |")

    lines.extend([
        "",
        "## 3. Lưu ý an toàn",
        "- Các phím tắt toàn cục sẽ **tạm khóa tự động** khi bạn đang mở hộp thoại khóa màn hình (ví dụ: Trạm thu phí, Đổi biển số, Chốt ca Admin) để tránh bấm nhầm thao tác ở cửa sổ phía sau.",
        "- Các phím soạn thảo tiêu chuẩn (`Ctrl+C`, `Ctrl+V`, `Ctrl+X`, `Ctrl+A`) luôn hoạt động bình thường trong mọi ô nhập biển số và tìm kiếm.",
        "",
    ])
    return "\n".join(lines)


def load_doc_content(filename: str, fallback_text: str = "") -> tuple:
    """Đọc nội dung tài liệu từ tệp; trả về (text, file_path)."""
    fpath = get_doc_file_path(filename)
    if os.path.isfile(fpath):
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                return f.read(), fpath
        except Exception:
            pass
    return fallback_text, fpath
