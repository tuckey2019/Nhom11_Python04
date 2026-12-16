import tkinter as tk
from tkinter import messagebox, ttk, filedialog, simpledialog
from datetime import datetime, timedelta
import math
import random
import json
import os

from managers.parking_manager import ParkingManager
from ai_core.knn_classifier import KNNClassifier
from models.vehicle import MiniCar, StandardCar, LargeCar, Motorbike, LuxuryCar
from config import ADMIN_MASTER_KEY, ADMIN_PIN_CODE
from utils.security import SecurityManager
from utils.json_handler import JSONHandler
from utils.extensions import ExchangeRateAPI, DataValidator, AuthManager, SecurityHelper, CurrencyManager, WeatherManager, VietQRManager, InvoiceQRManager
from utils.help_docs import SHORTCUT_SPECS, CONTEXT_SHORTCUT_NOTES, generate_shortcuts_markdown, load_doc_content, get_doc_file_path

CATEGORY_DISPLAY = {
    "Ngoai San": "Ngoài Sân",
    "Nha Tang": "Nhà Tầng",
    "Tang Ham": "Tầng Hầm"
}

SUBZONE_DISPLAY = {
    "San Xe May": "Sân Xe Máy",
    "San O To": "Sân Ô Tô",
    "Tang 1 (Xe May)": "Tầng 1 (Xe Máy)",
    "Tang 2 (Xe May)": "Tầng 2 (Xe Máy)",
    "Tang 3 (Xe May)": "Tầng 3 (Xe Máy)",
    "Tang 4 (Xe May)": "Tầng 4 (Xe Máy)",
    "Tang 5 (Xe May)": "Tầng 5 (Xe Máy)",
    "Ham O To B1": "Hầm Ô Tô B1",
    "Ham O To B2": "Hầm Ô Tô B2",
    "Ham O To B3": "Hầm Ô Tô B3",
}

VEHICLE_TYPE_MAP = {
    "Motorbike": "Xe máy",
    "MiniCar": "Ô tô nhỏ",
    "StandardCar": "Ô tô tiêu chuẩn",
    "LargeCar": "Ô tô cỡ lớn",
    "LuxuryCar": "Xe sang VIP"
}

SLOT_TYPE_MAP = {
    "motorbike_eco": "Xe máy tiết kiệm (-40%)",
    "motorbike_std": "Xe máy tiêu chuẩn",
    "compact": "Ô tô cỡ nhỏ (-20%)",
    "standard": "Ô tô tiêu chuẩn",
    "vip": "Ô tô VIP sang trọng (+20%)",
    "large": "Ô tô kích thước lớn"
}

class LiveStatsPanel(tk.LabelFrame):
    """Custom Widget ke thua tu tk.LabelFrame - Thong ke cong suat bai xe thoi gian thuc"""
    def __init__(self, master, manager, **kwargs):
        super().__init__(master, text="[ CÔNG SUẤT BÃI XE ]", font=("Arial", 9, "bold"), fg="#37474F", bg="#ECEFF1", padx=8, pady=4, **kwargs)
        self.manager = manager
        self.lbl_car = tk.Label(self, text="Ô tô    : 0 / 80 (Trống: 80)", font=("Arial", 8), bg="#ECEFF1", anchor="w")
        self.lbl_car.pack(fill=tk.X)
        self.lbl_bike = tk.Label(self, text="Xe máy  : 0 / 120 (Trống: 120)", font=("Arial", 8), bg="#ECEFF1", anchor="w")
        self.lbl_bike.pack(fill=tk.X)
        self.lbl_total = tk.Label(self, text="Lấp đầy : 0% [THÔNG THOÁNG]", font=("Arial", 8, "bold"), fg="#2E7D32", bg="#ECEFF1", anchor="w")
        self.lbl_total.pack(fill=tk.X)
        self.update_stats()

    def update_stats(self):
        try:
            bike_slots = [s for sid, s in self.manager.slots.items() if sid == s.slot_id and (s.slot_id.startswith("SA") or s.slot_id.startswith("T"))]
            total_bike = len(bike_slots) or 120
            occ_bike = len([s for s in bike_slots if s.is_occupied])
            free_bike = total_bike - occ_bike

            car_slots = [s for sid, s in self.manager.slots.items() if sid == s.slot_id and (s.slot_id.startswith("SB") or s.slot_id.startswith("B"))]
            total_car = len(car_slots) or 80
            occ_car = len([s for s in car_slots if s.is_occupied])
            free_car = total_car - occ_car

            total_all = total_bike + total_car
            total_occ = occ_bike + occ_car
            pct = round((total_occ / total_all) * 100) if total_all > 0 else 0

            status_str = "THÔNG THOÁNG"
            status_color = "#2E7D32"
            if pct >= 95:
                status_str = "QUÁ TẢI"
                status_color = "#C62828"
            elif pct >= 80:
                status_str = "SẮP HẾT CHỖ"
                status_color = "#E65100"

            self.lbl_car.config(text=f"Ô tô    : {occ_car} / {total_car} (Trống: {free_car})")
            self.lbl_bike.config(text=f"Xe máy  : {occ_bike} / {total_bike} (Trống: {free_bike})")
            self.lbl_total.config(text=f"Lấp đầy : {pct}% [{status_str}]", fg=status_color)
        except Exception:
            pass


class SmartParkingApp:
    def __init__(self, root, user_role="Staff", current_user="admin", on_logout=None):
        self.root = root
        self.user_role = user_role
        self.current_user = current_user
        self.on_logout = on_logout
        self._is_active = True
        self._weather_timer_id = None
        self._sensor_timer_id = None
        self._sensor_queue_win = None
        self._sensor_queue_tree = None
        self._sensor_queue_lbls = {}
        self._shortcuts_win = None
        self._user_guide_win = None
        self._menubar = None
        self._help_menu = None
        self.sensor_demo_mode = "random"
        display_role = "Admin Tổng (Super Admin) " if AuthManager.is_super_admin(current_user) else user_role
        self.root.title(f"Smart Parking System - Xin chào: {current_user} ({display_role})")
        self.root.resizable(True, True)
        self._setup_menu_bar()
        
        # --- CĂN GIỮA MÀN HÌNH CHÍNH ---
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        self.root.minsize(0, 0)
        self.root.maxsize(screen_width, screen_height)
        app_width = min(1200, max(1000, screen_width - 80))
        app_height = min(800, max(620, screen_height - 70))
        x = max(10, int((screen_width / 2) - (app_width / 2)))
        y = max(10, int((screen_height / 2) - (app_height / 2)))
        self.root.geometry(f"{app_width}x{app_height}+{x}+{y}")
        self.root.minsize(1000, 600)

        self.manager = ParkingManager()
        self.ai_model = KNNClassifier(k=3)
        self.current_category = "Ngoai San"
        self.current_subzone = "San Xe May"

        # Khởi động tự động quét ngầm Tỷ giá (1 tiếng) và Thời tiết (15 phút)
        CurrencyManager.start_background_updater(interval_seconds=3600)
        WeatherManager.start_background_updater(interval_seconds=900)

        # --- 1. THANH CÔNG CỤ TRÊN CÙNG (Vừa khít minsize 1000px, không tràn nút) ---
        self.frame_top = tk.Frame(self.root, bg="#263238", pady=8, padx=6)
        self.frame_top.pack(side=tk.TOP, fill=tk.X)
        
        tk.Label(self.frame_top, text="Ca:", fg="white", bg="#263238", font=("Arial", 9, "bold")).pack(side=tk.LEFT, padx=(0, 3))
        self.combo_shift = ttk.Combobox(self.frame_top, values=["Ca Sáng (06h-14h)", "Ca Chiều (14h-22h)", "Ca Đêm (22h-06h)"], state="readonly", width=14)
        self.combo_shift.current(0)
        self.combo_shift.pack(side=tk.LEFT, padx=2)

        tk.Label(self.frame_top, text="|", fg="#78909C", bg="#263238", font=("Arial", 10)).pack(side=tk.LEFT, padx=3)
        tk.Label(self.frame_top, text="Khu:", fg="#FFD54F", bg="#263238", font=("Arial", 9, "bold")).pack(side=tk.LEFT, padx=(0, 3))

        # 3 Nút Khu vực lớn: [ Ngoài Sân ]  [ Nhà Tầng ]  [ Tầng Hầm ]
        self.btn_categories = {}
        for cat in ["Ngoai San", "Nha Tang", "Tang Ham"]:
            btn = tk.Button(self.frame_top, text=CATEGORY_DISPLAY.get(cat, cat), font=("Arial", 9, "bold"),
                            command=lambda c=cat: self.select_category(c),
                            relief="raised", bd=2, padx=4, pady=2, cursor="hand2")
            btn.pack(side=tk.LEFT, padx=1)
            self.btn_categories[cat] = btn
        
        tk.Button(self.frame_top, text="Thoát", command=self.logout, bg="#F44336", fg="white", font=("Arial", 9, "bold"), padx=5).pack(side=tk.RIGHT, padx=(3, 4))
        short_role = "Admin" if AuthManager.is_super_admin(self.current_user) else self.user_role
        tk.Label(self.frame_top, text=f"{self.current_user}({short_role})", fg="#80D8FF", bg="#263238", font=("Arial", 8, "bold")).pack(side=tk.RIGHT, padx=(0, 3))

        # Nút thông báo Báo cáo / Chốt ca CSV
        self.btn_report_bell = tk.Button(
            self.frame_top,
            text="Báo cáo(0)",
            command=self.open_shift_reports_history,
            bg="#37474F",
            fg="white",
            font=("Arial", 8, "bold"),
            cursor="hand2",
            padx=5,
            pady=2,
            relief="raised"
        )
        self.btn_report_bell.pack(side=tk.RIGHT, padx=2)

        # Nút Hàng chờ Cảm biến & Cảnh báo Xe Đỗ Nhầm
        self.btn_sensor_queue = tk.Button(
            self.frame_top,
            text="Cảm biến(0)",
            command=self.open_sensor_queue_window,
            bg="#37474F",
            fg="#B0BEC5",
            font=("Arial", 8, "bold"),
            cursor="hand2",
            padx=5,
            pady=2,
            relief="raised"
        )
        self.btn_sensor_queue.pack(side=tk.RIGHT, padx=2)

        tk.Button(self.frame_top, text="Tỷ Giá", command=self.open_currency_rates, bg="#00897B", fg="white", font=("Arial", 8, "bold"), cursor="hand2", padx=4, pady=2).pack(side=tk.RIGHT, padx=2)
        tk.Button(self.frame_top, text="Tìm xe", command=self.find_lost_car, bg="#FFC107", font=("Arial", 8, "bold"), padx=4, pady=2).pack(side=tk.RIGHT, padx=2)
        self.entry_search = tk.Entry(self.frame_top, font=("Arial", 9), width=9)
        self.entry_search.pack(side=tk.RIGHT, padx=2)
        self.entry_search.bind("<Return>", lambda e: self.find_lost_car())
        tk.Label(self.frame_top, text="Tìm BS:", fg="white", bg="#263238", font=("Arial", 8)).pack(side=tk.RIGHT)

        # --- 2. KHU VỰC TREEVIEW LỊCH SỬ ---
        self.frame_bottom = tk.Frame(self.root, height=150)
        self.frame_bottom.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=8)
        
        cols = ("Time", "Action", "Ticket", "Plate", "Slot", "Type", "Fee")
        self.tree = ttk.Treeview(self.frame_bottom, columns=cols, show="headings", height=5)
        for col, width, text in zip(cols, [90, 175, 95, 130, 115, 135, 100], ["Thời gian", "Hành động", "Mã vé", "Biển số", "Vị trí", "Loại xe", "Thu tiền"]):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor=tk.CENTER)
        self.tree.tag_configure("in_transit", background="#FFFDE7", foreground="#F57F17")
        self.tree.tag_configure("success", background="#E8F5E9", foreground="#1B5E20")
        self.tree.tag_configure("warning", background="#FFF3E0", foreground="#E65100")
        self.tree.tag_configure("alert", background="#FFEBEE", foreground="#C62828")
        self.tree.tag_configure("normal", background="white", foreground="#212121")
        self.tree.bind("<Double-1>", lambda e: self.open_sensor_queue_window())
        self.tree.pack(fill=tk.BOTH, expand=True)

        # --- 3. KHU VỰC GIỮA ---
        self.frame_middle = tk.Frame(self.root)
        self.frame_middle.pack(fill=tk.BOTH, expand=True)

        self.frame_map = tk.Frame(self.frame_middle, width=800, bg="white")
        self.frame_map.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Thanh chọn Phân khu / Tầng con (Subzones)
        self.frame_subzones = tk.Frame(self.frame_map, bg="#ECEFF1", pady=6, padx=15, relief="groove", bd=1)
        self.frame_subzones.pack(side=tk.TOP, fill=tk.X)

        self.lbl_subzone_title = tk.Label(self.frame_subzones, text="Chọn Vị trí:", bg="#ECEFF1", font=("Arial", 10, "bold"), fg="#37474F")
        self.lbl_subzone_title.pack(side=tk.LEFT, padx=(0, 10))

        self.frame_subzone_btns = tk.Frame(self.frame_subzones, bg="#ECEFF1")
        self.frame_subzone_btns.pack(side=tk.LEFT, fill=tk.X)

        self.canvas = tk.Canvas(self.frame_map, bg="white")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", lambda event: self.draw_floor(canvas_w=event.width))

        # Khung điều khiển bên phải (Hỗ trợ cuộn tự động chống tràn/che khuất trên mọi kích thước màn hình)
        self.control_container = tk.Frame(self.frame_middle, width=330, bg="#f2f2f2")
        self.control_container.pack(side=tk.RIGHT, fill=tk.Y)
        self.control_container.pack_propagate(False)
        self.control_container.grid_rowconfigure(0, weight=1)
        self.control_container.grid_columnconfigure(0, weight=1)

        self.control_canvas = tk.Canvas(self.control_container, bg="#f2f2f2", highlightthickness=0)
        self.control_scrollbar = ttk.Scrollbar(self.control_container, orient="vertical", command=self.control_canvas.yview)
        self.frame_control = tk.Frame(self.control_canvas, bg="#f2f2f2", padx=12, pady=6)

        self._ctrl_win = self.control_canvas.create_window((0, 0), window=self.frame_control, anchor="nw")

        def _update_ctrl_scrollbar():
            self.control_canvas.configure(scrollregion=self.control_canvas.bbox("all"))
            if self.frame_control.winfo_reqheight() > self.control_canvas.winfo_height():
                self.control_scrollbar.grid(row=0, column=1, sticky="ns")
            else:
                self.control_scrollbar.grid_forget()

        def _on_ctrl_frame_cfg(e):
            _update_ctrl_scrollbar()

        def _on_ctrl_canvas_cfg(e):
            self.control_canvas.itemconfig(self._ctrl_win, width=e.width)
            _update_ctrl_scrollbar()

        self.frame_control.bind("<Configure>", _on_ctrl_frame_cfg)
        self.control_canvas.bind("<Configure>", _on_ctrl_canvas_cfg)
        self.control_canvas.configure(yscrollcommand=self.control_scrollbar.set)
        self.control_canvas.grid(row=0, column=0, sticky="nsew")

        def _on_ctrl_mousewheel(event):
            if self.frame_control.winfo_reqheight() > self.control_canvas.winfo_height():
                self.control_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        self.control_container.bind("<Enter>", lambda e: self.control_canvas.bind_all("<MouseWheel>", _on_ctrl_mousewheel))
        self.control_container.bind("<Leave>", lambda e: self.control_canvas.unbind_all("<MouseWheel>"))

        tk.Label(self.frame_control, text="Loại xe:", bg="#f2f2f2", fg="red", font=("Arial", 9, "bold")).pack(anchor="w")
        self.combo_type = ttk.Combobox(self.frame_control, values=["Tự động (Dùng AI)", "Xe máy", "Xe cỡ nhỏ", "Xe tiêu chuẩn", "Xe cỡ lớn", "Xe sang VIP"], state="readonly")
        self.combo_type.current(0)
        self.combo_type.pack(fill=tk.X, pady=(0, 2))
        self.combo_type.bind("<<ComboboxSelected>>", self.toggle_input_mode)

        f_weather = tk.Frame(self.frame_control, bg="#f2f2f2")
        f_weather.pack(fill=tk.X, pady=(2, 1))
        tk.Label(f_weather, text="Thời tiết:", bg="#f2f2f2", fg="#0277BD", font=("Arial", 9, "bold")).pack(side=tk.LEFT)
        self.lbl_weather_info = tk.Label(f_weather, text="Đang đồng bộ...", font=("Arial", 8, "italic"), bg="#f2f2f2", fg="#455A64")
        self.lbl_weather_info.pack(side=tk.RIGHT)

        self.combo_weather = ttk.Combobox(self.frame_control, values=[
            "Tự động (Trạm thời tiết)",
            "Trời Mưa (Ưu tiên trong nhà)",
            "Nắng gắt (Ưu tiên trong nhà)",
            "Thời tiết đẹp (Bình thường)"
        ], state="readonly")
        self.combo_weather.current(0)
        self.combo_weather.pack(fill=tk.X, pady=(0, 3))
        self.combo_weather.bind("<<ComboboxSelected>>", self.on_weather_changed)

        f_plate_hdr = tk.Frame(self.frame_control, bg="#f2f2f2")
        f_plate_hdr.pack(fill=tk.X, pady=(2, 1))
        tk.Label(f_plate_hdr, text="Biển số xe:", bg="#f2f2f2", fg="blue", font=("Arial", 9, "bold")).pack(side=tk.LEFT)
        tk.Button(f_plate_hdr, text="Giả lập quét thẻ", bg="#FF9800", fg="white", font=("Arial", 8, "bold"), padx=6, pady=1, command=self.simulate_sensor, cursor="hand2").pack(side=tk.RIGHT)

        self.entry_plate = tk.Entry(self.frame_control, font=("Arial", 11))
        self.entry_plate.pack(fill=tk.X, pady=(0, 3))

        f_dim = tk.Frame(self.frame_control, bg="#f2f2f2")
        f_dim.pack(fill=tk.X, pady=(0, 3))

        f_len = tk.Frame(f_dim, bg="#f2f2f2")
        f_len.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        tk.Label(f_len, text="Dài (mm):", bg="#f2f2f2", font=("Arial", 8)).pack(anchor="w")
        self.entry_length = tk.Entry(f_len, font=("Arial", 10))
        self.entry_length.pack(fill=tk.X)

        f_wid = tk.Frame(f_dim, bg="#f2f2f2")
        f_wid.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Label(f_wid, text="Rộng (mm):", bg="#f2f2f2", font=("Arial", 8)).pack(anchor="w")
        self.entry_width = tk.Entry(f_wid, font=("Arial", 10))
        self.entry_width.pack(fill=tk.X)

        self.var_vip = tk.BooleanVar(value=False)
        self.chk_vip = tk.Checkbutton(self.frame_control, text="Yêu cầu ô VIP (+20% phí)", variable=self.var_vip, bg="#f2f2f2", font=("Arial", 8, "bold"), fg="#D84315")
        self.chk_vip.pack(anchor="w", pady=(0, 3))

        # Các nút nghiệp vụ chính
        tk.Button(self.frame_control, text="1. Quét AI & Xếp chỗ", bg="#4CAF50", fg="white", font=("Arial", 10, "bold"), pady=3, command=self.handle_checkin).pack(fill=tk.X, pady=(0, 3))

        f_btns_mid = tk.Frame(self.frame_control, bg="#f2f2f2")
        f_btns_mid.pack(fill=tk.X, pady=(0, 3))
        tk.Button(f_btns_mid, text="2. Vé tháng", bg="#9C27B0", fg="white", font=("Arial", 9, "bold"), pady=2, command=self.register_monthly).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))
        tk.Button(f_btns_mid, text="3. Đổi biển số", bg="#2196F3", fg="white", font=("Arial", 9, "bold"), pady=2, command=self.update_license_plate).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

        tk.Button(self.frame_control, text="4. Thu phí & Xuất bãi", bg="#f44336", fg="white", font=("Arial", 10, "bold"), pady=3, command=self.handle_checkout).pack(fill=tk.X, pady=(0, 4))

        # --- PHÂN QUYỀN ADMIN & BÀN GIAO CA ---
        if self.user_role == "Admin":
            f_admin = tk.Frame(self.frame_control, bg="#f2f2f2")
            f_admin.pack(fill=tk.X, pady=(0, 2))
            tk.Button(f_admin, text="Quản lý NV", bg="#9C27B0", fg="white", font=("Arial", 8, "bold"), pady=2, command=self.manage_users).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))
            tk.Button(f_admin, text="Chốt ca Doanh thu", bg="#795548", fg="white", font=("Arial", 8, "bold"), pady=2, command=self.decrypt_audit_logs).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

            f_admin_2 = tk.Frame(self.frame_control, bg="#f2f2f2")
            f_admin_2.pack(fill=tk.X, pady=(0, 2))
            tk.Button(f_admin_2, text="Xuất Báo Cáo", bg="#607D8B", fg="white", font=("Arial", 8, "bold"), pady=2, command=self.export_csv).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))
            tk.Button(f_admin_2, text="Đối soát File CSV", bg="#00897B", fg="white", font=("Arial", 8, "bold"), pady=2, command=self.verify_csv_report).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

            f_admin_3 = tk.Frame(self.frame_control, bg="#f2f2f2")
            f_admin_3.pack(fill=tk.X, pady=(0, 4))
            tk.Button(f_admin_3, text="Lịch Sử Báo Cáo", bg="#37474F", fg="white", font=("Arial", 8, "bold"), pady=2, command=self.open_shift_reports_history).pack(fill=tk.X)
        else:
            f_staff = tk.Frame(self.frame_control, bg="#f2f2f2")
            f_staff.pack(fill=tk.X, pady=(0, 2))
            tk.Button(f_staff, text="Bàn giao ca (Xuất CSV)", bg="#607D8B", fg="white", font=("Arial", 9, "bold"), pady=2, command=self.export_csv).pack(fill=tk.X)

            f_staff_2 = tk.Frame(self.frame_control, bg="#f2f2f2")
            f_staff_2.pack(fill=tk.X, pady=(0, 4))
            tk.Button(f_staff_2, text="Lịch Sử Báo Cáo", bg="#37474F", fg="white", font=("Arial", 8, "bold"), pady=2, command=self.open_shift_reports_history).pack(fill=tk.X)

        # The Thong Ke Mini (Live Stats Panel)
        self.live_stats = LiveStatsPanel(self.frame_control, self.manager)
        self.live_stats.pack(fill=tk.X, pady=(4, 2))

        # Kích hoạt khu vực ban đầu & tiêu điểm & phím tắt toàn cục
        self.select_category("Ngoai San")
        self._register_global_shortcuts()
        self._init_timer_ids = [
            self.root.after(100, lambda: self.draw_floor()),
            self.root.after(300, lambda: self.draw_floor()),
            self.root.after(350, self.update_weather_display),
            self.root.after(400, self.update_report_bell),
            self.root.after(450, self._sensor_queue_tick),
            self.root.after(150, lambda: [self.root.lift(), self.root.focus_force(), getattr(self, 'entry_plate', None) and self.entry_plate.winfo_exists() and self.entry_plate.focus_set()])
        ]

    # ================= LOGIC GIAO DIỆN & NGHIỆP VỤ =================

    def on_weather_changed(self, event=None):
        val = self.combo_weather.get()
        if "Mưa" in val:
            WeatherManager.set_manual_override("RAIN")
        elif "Nắng" in val:
            WeatherManager.set_manual_override("HEAT")
        elif "Thời tiết đẹp" in val:
            WeatherManager.set_manual_override("NORMAL")
        else:
            WeatherManager.set_manual_override("AUTO")
        self.update_weather_display()
        if hasattr(self, '_kiosk_reload_cb') and callable(self._kiosk_reload_cb):
            try:
                self._kiosk_reload_cb()
            except Exception:
                pass

    def update_weather_display(self):
        if not getattr(self, '_is_active', True):
            return
        if not hasattr(self, 'lbl_weather_info') or not self.lbl_weather_info.winfo_exists():
            return
        w = WeatherManager.get_weather_status()
        cond = w.get("condition", "Bình thường")
        temp = w.get("temperature", 28.0)
        is_bad = w.get("is_bad_weather", False)
        
        color = "#C62828" if is_bad else "#2E7D32"
        txt = f"- {cond} ({temp}°C)"
        if is_bad:
            txt += " - [Ưu tiên trong nhà]"
            
        try:
            self.lbl_weather_info.config(text=txt, fg=color)
            self._weather_timer_id = self.root.after(15000, self.update_weather_display)
        except Exception:
            pass

    def toggle_input_mode(self, event=None):
        selection = self.combo_type.get()
        if "Tự động" in selection:
            self.entry_length.config(state="normal")
            self.entry_width.config(state="normal")
        else:
            self.entry_length.delete(0, tk.END)
            self.entry_length.config(state="disabled")
            self.entry_width.delete(0, tk.END)
            self.entry_width.config(state="disabled")

    def select_category(self, category: str):
        """Chuyển đổi giữa 3 khu vực lớn: Ngoài Sân, Nhà Tầng, Tầng Hầm"""
        self.current_category = category
        for cat, btn in self.btn_categories.items():
            if cat == category:
                btn.config(bg="#1E88E5", fg="white", relief="sunken")
            else:
                btn.config(bg="white", fg="#263238", relief="raised")
                
        # Xóa các nút phân khu cũ và sinh lại các nút phân khu tương ứng
        for child in self.frame_subzone_btns.winfo_children():
            child.destroy()
            
        subzones = self.manager.categories.get(category, [])
        if self.current_subzone not in subzones and subzones:
            self.current_subzone = subzones[0]
            
        self.btn_subzones = {}
        for subz in subzones:
            btn = tk.Button(self.frame_subzone_btns, text=SUBZONE_DISPLAY.get(subz, subz), font=("Arial", 10, "bold"),
                            command=lambda s=subz: self.select_subzone(s),
                            relief="raised", bd=2, padx=12, pady=2, cursor="hand2")
            btn.pack(side=tk.LEFT, padx=5)
            self.btn_subzones[subz] = btn
            
        self.update_subzone_buttons()
        self.draw_floor()

    def select_subzone(self, subzone: str):
        """Chuyển đổi phân khu con (Ví dụ: San Xe May / San O To, Tang 1 (Xe May) / 2 / 3)"""
        self.current_subzone = subzone
        self.update_subzone_buttons()
        self.draw_floor()

    def update_subzone_buttons(self):
        if hasattr(self, 'btn_subzones'):
            for subz, btn in self.btn_subzones.items():
                if subz == self.current_subzone:
                    btn.config(bg="#43A047", fg="white", relief="sunken")
                else:
                    btn.config(bg="#CFD8DC", fg="#263238", relief="raised")

    def switch_floor(self, floor_or_slot):
        """Hỗ trợ tương thích ngược khi gọi switch_floor"""
        cat, subz = self.manager.get_slot_location(floor_or_slot)
        self.select_category(cat)
        self.select_subzone(subz)

    def update_treeview(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for log in reversed(self.manager.history):
            act = str(log[1]) if len(log) > 1 else ""
            if "ĐANG VÀO" in act:
                tag = "in_transit"
            elif "THÀNH CÔNG" in act:
                tag = "success"
            elif "SAI BÃI" in act:
                tag = "alert"
            elif "SAI Ô" in act or "CẬP NHẬT" in act:
                tag = "warning"
            else:
                tag = "normal"
            self.tree.insert("", "end", values=log, tags=(tag,))

    def simulate_sensor(self):
        if "Tu dong" not in self.combo_type.get() and "Tự động" not in self.combo_type.get():
            messagebox.showinfo("Thông báo", "Đang ở chế độ Nhập tay, cảm biến tự động đã bị vô hiệu hóa.")
            return
        is_bike = (random.random() < 0.60)
        if is_bike:
            self.entry_length.delete(0, tk.END)
            self.entry_length.insert(0, str(random.choice([1800, 1900, 2000])))
            self.entry_width.delete(0, tk.END)
            self.entry_width.insert(0, str(random.choice([680, 720, 750])))
            self.entry_plate.delete(0, tk.END)
            self.entry_plate.insert(0, f"59P{random.randint(1,9)}-{random.randint(100,999)}.{random.randint(10,99)}")
            self.var_vip.set(False)
        else:
            l = random.choice([3200, 3500, 4400, 4700, 5200])
            w = random.choice([1600, 1750, 1800, 1900])
            self.entry_length.delete(0, tk.END)
            self.entry_length.insert(0, str(l))
            self.entry_width.delete(0, tk.END)
            self.entry_width.insert(0, str(w))
            self.entry_plate.delete(0, tk.END)
            self.entry_plate.insert(0, f"{random.randint(11, 99)}A-{random.randint(100,999)}.{random.randint(10,99)}")
            # AI tu dong danh dau VIP neu la xe sang co kich thuoc >= 4700mm va rong >= 1850mm
            if l >= 4700 and w >= 1850:
                self.var_vip.set(True)
            else:
                self.var_vip.set(False)

    def draw_floor(self, canvas_w=None):
        """Vẽ sơ đồ 20 ô của Phân khu hiện tại, căn giữa chính xác trên Canvas"""
        if not getattr(self, '_is_active', True):
            return
        if not hasattr(self, 'canvas') or not self.canvas.winfo_exists():
            return
        self.canvas.delete("all")
        if canvas_w is None or canvas_w <= 1:
            canvas_w = self.canvas.winfo_width()
        if canvas_w <= 1:
            canvas_w = self.frame_map.winfo_width()
        if canvas_w <= 1:
            canvas_w = max(800, self.root.winfo_width() - 360)

        slot_w, slot_h, padding = 100, 75, 18
        grid_w = 5 * slot_w + 4 * padding  # 572 px
        x_start = max(30, (canvas_w - grid_w) // 2)
        y_start = 75

        # Tiêu đề khu vực
        zone_obj = self.manager.zones.get(self.current_subzone)
        prefix = zone_obj.slot_prefix if zone_obj else ""
        cat_disp = CATEGORY_DISPLAY.get(self.current_category, self.current_category).upper()
        subz_disp = SUBZONE_DISPLAY.get(self.current_subzone, self.current_subzone).upper()
        title_text = f"SƠ ĐỒ: {cat_disp} - {subz_disp} ({prefix}_01 -> {prefix}_20)"
        self.canvas.create_text(canvas_w // 2, 20, text=title_text, font=("Arial", 13, "bold"), fill="#263238")

        # Ghi chu / Legend nho (vừa khít chiều ngang 572px của lưới 5 ô)
        legend_y = 44
        self.canvas.create_rectangle(x_start, legend_y, x_start + 11, legend_y + 11, fill="#D1C4E9", outline="gray")
        self.canvas.create_text(x_start + 14, legend_y + 6, text="XM 3k", anchor="w", font=("Arial", 8))

        self.canvas.create_rectangle(x_start + 56, legend_y, x_start + 67, legend_y + 11, fill="#BBDEFB", outline="gray")
        self.canvas.create_text(x_start + 70, legend_y + 6, text="XM 5k", anchor="w", font=("Arial", 8))

        self.canvas.create_rectangle(x_start + 112, legend_y, x_start + 123, legend_y + 11, fill="#90EE90", outline="gray")
        self.canvas.create_text(x_start + 126, legend_y + 6, text="Chuẩn", anchor="w", font=("Arial", 8))

        self.canvas.create_rectangle(x_start + 172, legend_y, x_start + 183, legend_y + 11, fill="#FFE082", outline="gray")
        self.canvas.create_text(x_start + 186, legend_y + 6, text="VIP/Lớn", anchor="w", font=("Arial", 8))

        self.canvas.create_rectangle(x_start + 240, legend_y, x_start + 251, legend_y + 11, fill="#FFF59D", outline="#F57F17")
        self.canvas.create_text(x_start + 254, legend_y + 6, text="Đang vào", anchor="w", font=("Arial", 8))

        self.canvas.create_rectangle(x_start + 314, legend_y, x_start + 325, legend_y + 11, fill="#EF9A9A", outline="#37474F")
        self.canvas.create_text(x_start + 328, legend_y + 6, text="Đã đỗ", anchor="w", font=("Arial", 8))

        self.canvas.create_rectangle(x_start + 374, legend_y, x_start + 385, legend_y + 11, fill="#FFE0B2", outline="#E65100")
        self.canvas.create_text(x_start + 388, legend_y + 6, text="Chờ XN", anchor="w", font=("Arial", 8))

        self.canvas.create_rectangle(x_start + 442, legend_y, x_start + 453, legend_y + 11, fill="#FFB74D", outline="#D32F2F")
        self.canvas.create_text(x_start + 456, legend_y + 6, text="Sai bãi", anchor="w", font=("Arial", 8))

        # Xác định điều hướng luồng giao thông (Lối vào / Dốc lên / Lối ra / Dốc xuống) theo tầng thực tế
        entry_text = "Vào: CỔNG VÀO CHÍNH"
        entry_color = "#4CAF50"
        exit_text = "Ra: CỔNG RA (MẶT ĐẤT)"
        exit_color = "#F44336"

        if self.current_category == "Ngoai San":
            entry_text = "Vào: CỔNG VÀO BÃI SÂN"
            exit_text = "Ra: CỔNG RA TRẠM THU PHÍ"
        elif self.current_category == "Nha Tang":
            if self.current_subzone == "Tang 1 (Xe May)":
                entry_text = "Vào: CỔNG VÀO TÒA NHÀ"
                exit_text = "Ra: CỔNG RA MẶT ĐẤT"
            elif self.current_subzone == "Tang 2 (Xe May)":
                entry_text = "Vào: DỐC TỪ TẦNG 1 LÊN"
                entry_color = "#0288D1"
                exit_text = "Ra: DỐC XUỐNG TẦNG 1"
                exit_color = "#FB8C00"
            elif self.current_subzone == "Tang 3 (Xe May)":
                entry_text = "Vào: DỐC TỪ TẦNG 2 LÊN"
                entry_color = "#0288D1"
                exit_text = "Ra: DỐC XUỐNG TẦNG 2"
                exit_color = "#FB8C00"
            elif self.current_subzone == "Tang 4 (Xe May)":
                entry_text = "Vào: DỐC TỪ TẦNG 3 LÊN"
                entry_color = "#0288D1"
                exit_text = "Ra: DỐC XUỐNG TẦNG 3"
                exit_color = "#FB8C00"
            elif self.current_subzone == "Tang 5 (Xe May)":
                entry_text = "Vào: DỐC TỪ TẦNG 4 LÊN"
                entry_color = "#0288D1"
                exit_text = "Ra: DỐC XUỐNG TẦNG 4"
                exit_color = "#FB8C00"
        elif self.current_category == "Tang Ham":
            if self.current_subzone == "Ham O To B1":
                entry_text = "Vào: DỐC TỪ MẶT ĐẤT XUỐNG"
                entry_color = "#00897B"
                exit_text = "Ra: DỐC LÊN MẶT ĐẤT"
                exit_color = "#F44336"
            elif self.current_subzone == "Ham O To B2":
                entry_text = "Vào: DỐC TỪ HẦM B1 XUỐNG"
                entry_color = "#0288D1"
                exit_text = "Ra: DỐC LÊN HẦM B1"
                exit_color = "#FB8C00"
            elif self.current_subzone == "Ham O To B3":
                entry_text = "Vào: DỐC TỪ HẦM B2 XUỐNG"
                entry_color = "#0288D1"
                exit_text = "Ra: DỐC LÊN HẦM B2"
                exit_color = "#FB8C00"

        # Vẽ Lối vào / Dốc lên
        entry_w = 170
        self.canvas.create_rectangle(x_start, 62, x_start + entry_w, 82, fill=entry_color, outline="white", width=1)
        self.canvas.create_text(x_start + entry_w // 2, 72, text=entry_text, fill="white", font=("Arial", 8, "bold"))

        # Vẽ Lối ra / Dốc xuống
        exit_w = 195
        gate_out_x2 = x_start + grid_w
        gate_out_x1 = gate_out_x2 - exit_w
        self.canvas.create_rectangle(gate_out_x1, y_start + 4 * (slot_h + padding) + 12, gate_out_x2, y_start + 4 * (slot_h + padding) + 32, fill=exit_color, outline="white", width=1)
        self.canvas.create_text((gate_out_x1 + gate_out_x2) // 2, y_start + 4 * (slot_h + padding) + 22, text=exit_text, fill="white", font=("Arial", 8, "bold"))

        active_q_by_assigned = {
            q["assigned_slot"]: q
            for q in getattr(self.manager, "sensor_queue", [])
            if q.get("status") in ("IN_TRANSIT", "WRONG_SLOT", "WRONG_ZONE")
        }

        for i in range(1, 21):
            row, col = (i - 1) // 5, (i - 1) % 5
            x1 = x_start + col * (slot_w + padding)
            y1 = y_start + 14 + row * (slot_h + padding)
            slot_id = f"{prefix}_{i:02d}"
            
            slot_data = self.manager.slots.get(slot_id)
            if not slot_data:
                continue
                
            outline_color = "#37474F"
            outline_w = 2
            text_fill = "#1A237E" if not slot_data.is_occupied else "#B71C1C"

            if slot_data.is_occupied:
                v_obj = slot_data.current_vehicle
                p_status = getattr(v_obj, "parking_status", "OK") if v_obj else "OK"
                exp_sid = getattr(v_obj, "expected_slot", "") if v_obj else ""
                plate_str = v_obj.license_plate if v_obj else "ĐANG ĐỖ"
                q_item = active_q_by_assigned.get(slot_id)

                if p_status == "IN_TRANSIT":
                    rem_s = int(math.ceil(max(0.1, q_item.get("remaining_sec", 1.0)))) if q_item else 1
                    color = "#FFF59D"
                    outline_color = "#F57F17"
                    outline_w = 2
                    text_fill = "#E65100"
                    status_text = f"{plate_str}\n[VÀO {rem_s}s]"
                elif p_status == "WRONG_PENDING":
                    act_sid = q_item.get("actual_slot", "?") if q_item else "?"
                    q_st = q_item.get("status", "WRONG_SLOT") if q_item else "WRONG_SLOT"
                    if q_st == "WRONG_ZONE":
                        color = "#FFB74D"
                        outline_color = "#D32F2F"
                        outline_w = 3
                        text_fill = "#B71C1C"
                        status_text = f"{plate_str}\n[SAI->{act_sid}]"
                    else:
                        color = "#FFE0B2"
                        outline_color = "#E65100"
                        outline_w = 3
                        text_fill = "#BF360C"
                        status_text = f"{plate_str}\n[->{act_sid}?]"
                elif p_status == "WRONG_ZONE":
                    color = "#FFB74D"
                    outline_color = "#D32F2F"
                    outline_w = 3
                    status_text = f"{plate_str}\n[SAI BÃI]"
                elif p_status == "WRONG_SLOT" and exp_sid and exp_sid != slot_id:
                    color = "#EF9A9A"
                    outline_color = "#EF6C00"
                    outline_w = 3
                    status_text = f"{plate_str}\n(Từ {exp_sid})"
                else:
                    color = "#EF9A9A"
                    status_text = plate_str
            else:
                reserved_q = self.manager.get_pending_sensor_reservation(slot_id)
                if reserved_q:
                    color = "#FFCC80" if reserved_q.get("status") == "WRONG_ZONE" else "#FFE0B2"
                    outline_color = "#D32F2F"
                    outline_w = 3
                    text_fill = "#BF360C"
                    status_text = f"[CẢM BIẾN]\n{reserved_q.get('license_plate', '')}"
                elif slot_data.slot_type == "motorbike_eco":
                    color = "#D1C4E9"
                    status_text = "[XM-TK 3k]"
                elif slot_data.slot_type == "motorbike_std":
                    color = "#BBDEFB"
                    status_text = "[XM-TC 5k]"
                elif slot_data.slot_type == "vip":
                    color = "#FFE082"
                    status_text = "[VIP +20%]"
                elif slot_data.slot_type == "large":
                    color = "#FFE0B2"
                    status_text = "[XE LỚN]"
                elif slot_data.slot_type == "compact":
                    color = "#C8E6C9"
                    status_text = "[NHỎ -20%]"
                else:
                    color = "#90EE90"
                    status_text = "[CHUẨN]"
                
            self.canvas.create_rectangle(x1, y1, x1+slot_w, y1+slot_h, fill=color, outline=outline_color, width=outline_w, tags=(slot_id,))
            self.canvas.create_text(x1 + slot_w/2, y1 + 22, text=slot_id, font=("Arial", 11, "bold"), fill="#212121", tags=(slot_id,))
            self.canvas.create_text(x1 + slot_w/2, y1 + 50, text=status_text, font=("Arial", 8, "bold"), fill=text_fill, justify="center", tags=(slot_id,))
            self.canvas.tag_bind(slot_id, "<Button-1>", lambda event, sid=slot_id: self.handle_slot_click(sid))

        if hasattr(self, "live_stats"):
            self.live_stats.update_stats()

    def handle_checkin(self):
        plate = self.entry_plate.get().strip().upper()
        manual = self.combo_type.get()
        if not plate: return messagebox.showwarning("Lỗi", "Vui lòng nhập biển số xe!")
        
        if not DataValidator.check_plate(plate):
            return messagebox.showerror("Lỗi định dạng", "Biển số sai định dạng!\nVí dụ: 41A-872.51 hoặc 59P1-123.45")

        # Kiểm tra trùng biển số: Xe đã có mặt trong bãi
        existing_slot = self.manager.search_vehicle(plate)
        if existing_slot:
            cat, subz = self.manager.get_slot_location(existing_slot)
            return messagebox.showerror("Trùng biển số", f"Xe {plate} đang đỗ tại {CATEGORY_DISPLAY.get(cat, cat)} - {SUBZONE_DISPLAY.get(subz, subz)} (Ô {existing_slot}).\nKhông thể check-in trùng!")

        if "Tu dong" in manual or "Tự động" in manual:
            try:
                l_val = float(self.entry_length.get())
                w_val = float(self.entry_width.get())
                if l_val <= 0 or w_val <= 0:
                    return messagebox.showerror("Lỗi kích thước", "Chiều dài và chiều rộng phải lớn hơn 0 mm!")
                if l_val > 15000 or w_val > 4000:
                    return messagebox.showerror("Lỗi quá khổ", "Kích thước xe vượt giới hạn bãi đỗ (tối đa 15.000 x 4.000 mm)!")
                if l_val < 2500 and w_val < 1000:
                    car_type = "Motorbike"
                    self.var_vip.set(False)
                else:
                    car_type = self.ai_model.predict(l_val, w_val)
                    if car_type == "LuxuryCar" or (l_val >= 4700 and w_val >= 1850):
                        car_type = "LuxuryCar"
                        self.var_vip.set(True)
                    elif self.var_vip.get():
                        car_type = "LuxuryCar"
            except ValueError: 
                return messagebox.showerror("Lỗi định dạng", "Kích thước phải là số dương!\nNhập số hợp lệ hoặc bấm 'Giả lập quét thẻ'.")
            except Exception: 
                return messagebox.showerror("Lỗi", "Vui lòng nhập kích thước hoặc bấm 'Giả lập quét thẻ'!")
        else:
            if "sang" in manual.lower() or "vip" in manual.lower() or "luxury" in manual.lower():
                car_type = "LuxuryCar"
                self.var_vip.set(True)
            elif "Xe may" in manual or "Xe máy" in manual:
                car_type = "Motorbike"
            elif "nho" in manual.lower() or "nhỏ" in manual.lower():
                car_type = "MiniCar"
            elif "tieu chuan" in manual.lower() or "tiêu chuẩn" in manual.lower():
                car_type = "StandardCar"
            else:
                car_type = "LargeCar"

        if car_type == "MiniCar": vehicle = MiniCar(plate)
        elif car_type == "StandardCar": vehicle = StandardCar(plate)
        elif car_type == "LargeCar": vehicle = LargeCar(plate)
        elif car_type == "LuxuryCar": vehicle = LuxuryCar(plate)
        else: vehicle = Motorbike(plate)
        
        try:
            vehicle.length = float(self.entry_length.get())
            vehicle.width = float(self.entry_width.get())
        except Exception:
            pass
            
        w_status = WeatherManager.get_weather_status()
        is_bad = w_status.get("is_bad_weather", False)
        is_vip_req = self.var_vip.get()
        allocated_slot = self.manager.auto_allocate_slot(vehicle, preferred_subzone=self.current_subzone, is_bad_weather=is_bad, is_vip=is_vip_req)
        if not allocated_slot: return messagebox.showerror("Hết chỗ", "Khu vực phù hợp đã hết chỗ trống!")
            
        self.manager.check_in(vehicle, allocated_slot, queue_mode=True, source_label="Xếp tự động (AI)")

        # Tự động chuyển giao diện sang đúng Khu vực và Vị trí của ô đỗ
        self._sync_ui_after_sensor_change(jump_to_slot=allocated_slot)
        self.entry_plate.delete(0, tk.END)
        self.entry_plate.focus_set()
        self.var_vip.set(False)

    SENSOR_DEMO_MODES = [
        ("Ngẫu nhiên (Random)", "random"),
        ("Giả lập: Đúng ô chỉ định", "ok"),
        ("Giả lập: Sai ô (cùng bãi)", "wrong_slot"),
        ("Giả lập: Sai bãi / Sai VIP", "wrong_zone"),
        ("Chiếm ô xe đang vào", "conflict"),
    ]

    def _sync_ui_after_sensor_change(self, jump_to_slot: str = None):
        """Đồng bộ lại sơ đồ 2D, bảng lịch sử, badge cảm biến và cửa sổ Hàng chờ sau mỗi thay đổi trạng thái."""
        if jump_to_slot:
            cat, subz = self.manager.get_slot_location(jump_to_slot)
            if cat and subz:
                self.select_category(cat)
                self.select_subzone(subz)
        self.draw_floor()
        self.update_treeview()
        self.update_sensor_queue_badge()
        self._refresh_sensor_queue_window()
        if hasattr(self, 'live_stats'):
            self.live_stats.update_stats()

    def update_sensor_queue_badge(self):
        """Cập nhật màu và số đếm trên nút Hàng chờ cảm biến ở thanh công cụ trên cùng."""
        if not hasattr(self, "btn_sensor_queue") or not self.btn_sensor_queue.winfo_exists():
            return
        counts = self.manager.get_sensor_queue_counts()
        wrong = counts.get("wrong", 0)
        in_transit = counts.get("in_transit", 0)
        total_tracked = self.manager.sensor_stats.get("total", 0)
        if wrong > 0:
            self.btn_sensor_queue.config(
                text=f"Sai chỗ({wrong})",
                bg="#D32F2F",
                fg="white"
            )
        elif in_transit > 0:
            self.btn_sensor_queue.config(
                text=f"Đang vào({in_transit})",
                bg="#F57C00",
                fg="white"
            )
        elif counts.get("total_queue", 0) > 0 or total_tracked > 0:
            done_cnt = counts.get("ok", 0) + counts.get("resolved", 0)
            self.btn_sensor_queue.config(
                text=f"Cảm biến({done_cnt})",
                bg="#00695C",
                fg="white"
            )
        else:
            self.btn_sensor_queue.config(
                text="Cảm biến(0)",
                bg="#37474F",
                fg="#B0BEC5"
            )

    def _sensor_queue_tick(self):
        """Timer chạy ngầm mỗi 250ms đếm ngược các xe đang vào bãi và tự hoàn tất quét cảm biến."""
        if not getattr(self, "_is_active", True):
            return
        try:
            if not self.root.winfo_exists():
                return
        except Exception:
            return

        if getattr(self, "_sensor_timer_id", None):
            try:
                self.root.after_cancel(self._sensor_timer_id)
            except Exception:
                pass
            self._sensor_timer_id = None

        sec_changed = False
        to_complete = []
        in_transit_items = [q for q in self.manager.sensor_queue if q.get("status") == "IN_TRANSIT"]
        for item in in_transit_items:
            old_rem = float(item.get("remaining_sec", 0.0))
            old_sec = int(math.ceil(max(0.0, old_rem)))
            new_rem = max(0.0, old_rem - 0.25)
            item["remaining_sec"] = new_rem
            new_sec = int(math.ceil(max(0.0, new_rem)))
            if new_sec != old_sec:
                sec_changed = True
            if new_rem <= 0.0:
                to_complete.append(item["ticket_code"])

        mismatch_beep = None
        for tk_code in to_complete:
            res = self.manager.complete_sensor_scan_for_entry(tk_code, mode=self.sensor_demo_mode)
            if res and res.get("status") in ("WRONG_SLOT", "WRONG_ZONE"):
                mismatch_beep = "hand" if res["status"] == "WRONG_ZONE" else "excl"

        if to_complete:
            self._sync_ui_after_sensor_change()
            if mismatch_beep:
                try:
                    import winsound
                    winsound.MessageBeep(winsound.MB_ICONHAND if mismatch_beep == "hand" else winsound.MB_ICONEXCLAMATION)
                except Exception:
                    pass
        elif sec_changed:
            self.draw_floor()
            self.update_sensor_queue_badge()
            self._refresh_sensor_queue_window()

        if getattr(self, "_is_active", True):
            self._sensor_timer_id = self.root.after(250, self._sensor_queue_tick)

    def _format_queue_row(self, entry: dict) -> tuple:
        """Chuẩn hóa dữ liệu hiển thị 1 dòng trong bảng Hàng chờ cảm biến."""
        st = entry.get("status", "IN_TRANSIT")
        assigned = entry.get("assigned_slot", "")
        actual = entry.get("actual_slot") or "Đang quét..."
        rem_sec = float(entry.get("remaining_sec", 0.0))

        if st == "IN_TRANSIT":
            rem_txt = f"{int(math.ceil(max(0.1, rem_sec)))}s"
            st_txt = "ĐANG VÀO BÃI"
            tag = "in_transit"
        elif st == "OK":
            rem_txt = "Xong"
            st_txt = "ĐÚNG Ô (Auto Đỏ)"
            tag = "ok"
        elif st == "WRONG_SLOT":
            rem_txt = "Chờ XN"
            st_txt = "SAI Ô (Khóa 2 ô)"
            tag = "wrong_slot"
        elif st == "WRONG_ZONE":
            rem_txt = "Chờ XN"
            st_txt = "SAI BÃI (Khóa 2 ô)"
            tag = "wrong_zone"
        elif st == "RESOLVED":
            rem_txt = "Đã XN"
            st_txt = "ĐÃ CẬP NHẬT SƠ ĐỒ"
            tag = "resolved"
        else:
            rem_txt = "Đã ra"
            st_txt = "ĐÃ XUẤT BÃI"
            tag = "exited"

        vals = (
            entry.get("ticket_code", ""),
            entry.get("license_plate", ""),
            entry.get("vehicle_type_disp", ""),
            assigned,
            actual,
            rem_txt,
            st_txt,
        )
        return vals, tag

    def _refresh_sensor_queue_window(self):
        """Làm mới nội dung cửa sổ Hàng chờ cảm biến nếu đang mở."""
        win = getattr(self, "_sensor_queue_win", None)
        if not win:
            return
        try:
            if not win.winfo_exists():
                self._sensor_queue_win = None
                return
        except Exception:
            self._sensor_queue_win = None
            return

        counts = self.manager.get_sensor_queue_counts()
        stats = getattr(self.manager, "sensor_stats", {})
        lbls = getattr(self, "_sensor_queue_lbls", {})

        if "total" in lbls:
            lbls["total"].config(text=f"Tổng đã quét: {stats.get('total', 0)} xe")
        if "in_transit" in lbls:
            lbls["in_transit"].config(text=f"Đang vào bãi: {counts.get('in_transit', 0)}")
        if "ok" in lbls:
            lbls["ok"].config(text=f"Vào đúng (Auto Đỏ): {stats.get('ok', 0)}")
        if "wrong" in lbls:
            lbls["wrong"].config(text=f"Sai chờ XN: {counts.get('wrong', 0)}")
        if "resolved" in lbls:
            lbls["resolved"].config(text=f"Đã đồng bộ: {stats.get('resolved', 0)}")

        tree = getattr(self, "_sensor_queue_tree", None)
        if tree and tree.winfo_exists():
            prev_sel = tree.selection()
            prev_iid = prev_sel[0] if prev_sel else None

            for iid in tree.get_children():
                tree.delete(iid)

            for entry in self.manager.sensor_queue:
                tk_code = entry.get("ticket_code", "")
                vals, tag = self._format_queue_row(entry)
                tree.insert("", tk.END, iid=tk_code, values=vals, tags=(tag,))

            if prev_iid and tree.exists(prev_iid):
                tree.selection_set(prev_iid)
                tree.focus(prev_iid)
            elif tree.get_children():
                first_iid = tree.get_children()[0]
                tree.selection_set(first_iid)
                tree.focus(first_iid)

        update_detail = getattr(self, "_update_sensor_queue_detail", None)
        if callable(update_detail):
            update_detail()

    def open_sensor_queue_window(self):
        """Mở cửa sổ Hàng chờ Cảm biến & Thống kê Xe vào bãi (không khóa màn hình chính)."""
        existing = getattr(self, "_sensor_queue_win", None)
        if existing:
            try:
                if existing.winfo_exists():
                    existing.deiconify()
                    existing.lift()
                    existing.focus_force()
                    self._refresh_sensor_queue_window()
                    return
            except Exception:
                self._sensor_queue_win = None

        win = tk.Toplevel(self.root)
        win.title("Hàng Chờ Cảm Biến & Giám Sát Xe Vào")
        win.configure(bg="#ECEFF1")
        win.minsize(780, 480)
        win.transient(self.root)
        self._sensor_queue_win = win

        win_w, win_h = 860, 560
        self.root.update_idletasks()
        rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
        rw, rh = max(900, self.root.winfo_width()), max(620, self.root.winfo_height())
        x = max(10, rx + (rw - win_w) // 2)
        y = max(10, ry + (rh - win_h) // 2)
        win.geometry(f"{win_w}x{win_h}+{x}+{y}")

        # 1. Banner TOP
        f_banner = tk.Frame(win, bg="#004D40", padx=14, pady=8)
        f_banner.pack(side=tk.TOP, fill=tk.X)
        tk.Label(
            f_banner,
            text="HÀNG CHỜ CẢM BIẾN & GIÁM SÁT XE VÀO BÃI",
            font=("Arial", 11, "bold"),
            fg="white",
            bg="#004D40"
        ).pack(anchor="w")
        tk.Label(
            f_banner,
            text="Xe quét thẻ vào bãi chờ 6s (~2-3 phút thực tế). Đúng ô -> Tự tô Đỏ | Sai vị trí -> Khóa 2 ô chờ xác nhận (Nhấp đúp để xem 2 cột).",
            font=("Arial", 8, "italic"),
            fg="#B2DFDB",
            bg="#004D40"
        ).pack(anchor="w", pady=(2, 0))

        # 2. Thanh nút hành động BOTTOM (pack trước body để không bao giờ bị cắt)
        f_actions = tk.Frame(win, bg="#CFD8DC", padx=12, pady=8, relief="ridge", bd=1)
        f_actions.pack(side=tk.BOTTOM, fill=tk.X)

        def get_selected_ticket():
            sel = tree.selection()
            if sel:
                return sel[0]
            kids = tree.get_children()
            return kids[0] if kids else None

        def do_flush_all_in_transit():
            pending = [q["ticket_code"] for q in self.manager.sensor_queue if q.get("status") == "IN_TRANSIT"]
            if not pending:
                return messagebox.showinfo("Thông báo", "Hiện không có xe nào đang di chuyển vào bãi cần quét nhanh.", parent=win)
            for tk_code in pending:
                self.manager.complete_sensor_scan_for_entry(tk_code, mode=self.sensor_demo_mode)
            self._sync_ui_after_sensor_change()

        def do_rescan_selected():
            tk_code = get_selected_ticket()
            if not tk_code:
                return messagebox.showinfo("Thông báo", "Vui lòng chọn 1 dòng xe trong bảng để quét lại.", parent=win)
            entry = next((q for q in self.manager.sensor_queue if q.get("ticket_code") == tk_code), None)
            if not entry or entry.get("status") in ("RESOLVED", "EXITED"):
                return messagebox.showwarning("Không thể quét lại", "Chỉ quét lại được xe chưa xuất bãi và chưa hoàn tất cập nhật chuyển ô.", parent=win)
            self.manager.rescan_queue_entry(tk_code, mode=self.sensor_demo_mode)
            self._sync_ui_after_sensor_change()

        def do_inspect_selected():
            tk_code = get_selected_ticket()
            if not tk_code:
                return messagebox.showinfo("Thông báo", "Chưa có xe nào trong danh sách để quan sát chi tiết.", parent=win)
            self.open_single_vehicle_inspector(tk_code)

        def do_clear_done():
            removed = self.manager.clear_completed_queue_entries()
            self._refresh_sensor_queue_window()
            self.update_sensor_queue_badge()
            if removed == 0:
                messagebox.showinfo("Thông báo", "Không có dòng đã xong nào để dọn (các xe Đang vào và Sai chờ XN luôn được giữ lại).", parent=win)

        def do_resolve_selected():
            tk_code = get_selected_ticket()
            if not tk_code:
                return messagebox.showinfo("Thông báo", "Vui lòng chọn 1 dòng xe đang báo SAI Ô / SAI BÃI để cập nhật.", parent=win)
            ok, msg = self.manager.resolve_queue_entry(tk_code)
            if not ok:
                return messagebox.showwarning("Chưa thể cập nhật", msg, parent=win)
            entry = next((q for q in self.manager.sensor_queue if q.get("ticket_code") == tk_code), None)
            target_sid = entry.get("actual_slot") if entry else None
            self._sync_ui_after_sensor_change(jump_to_slot=target_sid)
            messagebox.showinfo("Đã Cập Nhật Sơ Đồ", msg, parent=win)

        def do_resolve_all_wrong():
            wrong_cnt = self.manager.get_sensor_queue_counts().get("wrong", 0)
            if wrong_cnt == 0:
                return messagebox.showinfo("Thông báo", "Hiện không có xe nào bị đỗ sai vị trí cần cập nhật.", parent=win)
            res = self.manager.resolve_all_wrong_entries()
            self._sync_ui_after_sensor_change(jump_to_slot=res.get("last_slot"))
            summary = f"Đã cập nhật thành công {res['updated']} xe sang đúng ô cảm biến thực tế!"
            if res["failed"]:
                summary += "\n\nMột số xe chưa cập nhật được:\n- " + "\n- ".join(res["failed"])
            messagebox.showinfo("Kết Quả Đồng Bộ Hàng Loạt", summary, parent=win)

        def on_close_queue():
            self._update_sensor_queue_detail = None
            self._sensor_queue_tree = None
            self._sensor_queue_lbls = {}
            self._sensor_queue_win = None
            try:
                win.destroy()
            except Exception:
                pass

        tk.Button(f_actions, text="Quan sát 2 cột", command=do_inspect_selected, bg="#1565C0", fg="white", font=("Arial", 8, "bold"), padx=8, pady=4, cursor="hand2").pack(side=tk.LEFT, padx=(0, 5))
        tk.Button(f_actions, text="Quét lại", command=do_rescan_selected, bg="#455A64", fg="white", font=("Arial", 8, "bold"), padx=8, pady=4, cursor="hand2").pack(side=tk.LEFT, padx=(0, 5))
        tk.Button(f_actions, text="Dọn dòng xong", command=do_clear_done, bg="#607D8B", fg="white", font=("Arial", 8, "bold"), padx=8, pady=4, cursor="hand2").pack(side=tk.LEFT)

        tk.Button(f_actions, text="Đóng", command=on_close_queue, bg="#78909C", fg="white", font=("Arial", 8, "bold"), padx=10, pady=4, cursor="hand2").pack(side=tk.RIGHT, padx=(5, 0))
        tk.Button(f_actions, text="Cập nhật TẤT CẢ", command=do_resolve_all_wrong, bg="#C62828", fg="white", font=("Arial", 8, "bold"), padx=9, pady=4, cursor="hand2").pack(side=tk.RIGHT, padx=(5, 0))
        tk.Button(f_actions, text="Cập nhật dòng chọn", command=do_resolve_selected, bg="#E65100", fg="white", font=("Arial", 8, "bold"), padx=9, pady=4, cursor="hand2").pack(side=tk.RIGHT)

        # 3. Thanh KPI Thống kê & Thanh chọn chế độ Demo (TOP)
        f_kpi = tk.Frame(win, bg="white", padx=12, pady=7, relief="groove", bd=1)
        f_kpi.pack(side=tk.TOP, fill=tk.X, padx=12, pady=(8, 4))

        self._sensor_queue_lbls = {}
        kpi_defs = [
            ("total", "Tổng đã quét: 0 xe", "#263238"),
            ("in_transit", "Đang vào bãi: 0", "#E65100"),
            ("ok", "Vào đúng (Auto Đỏ): 0", "#2E7D32"),
            ("wrong", "Sai chờ XN: 0", "#C62828"),
            ("resolved", "Đã đồng bộ: 0", "#1565C0"),
        ]
        for key, init_txt, fg_col in kpi_defs:
            lbl = tk.Label(f_kpi, text=init_txt, font=("Arial", 9, "bold"), bg="white", fg=fg_col)
            lbl.pack(side=tk.LEFT, padx=(0, 14))
            self._sensor_queue_lbls[key] = lbl

        f_ctrl = tk.Frame(win, bg="#ECEFF1", padx=12, pady=4)
        f_ctrl.pack(side=tk.TOP, fill=tk.X)

        tk.Label(f_ctrl, text="Chế độ cảm biến:", font=("Arial", 9, "bold"), bg="#ECEFF1", fg="#37474F").pack(side=tk.LEFT, padx=(0, 6))
        cb_mode = ttk.Combobox(f_ctrl, values=[m[0] for m in self.SENSOR_DEMO_MODES], state="readonly", width=26)
        cur_idx = 0
        for idx, (_, key) in enumerate(self.SENSOR_DEMO_MODES):
            if key == self.sensor_demo_mode:
                cur_idx = idx
                break
        cb_mode.current(cur_idx)
        cb_mode.pack(side=tk.LEFT, padx=(0, 8))

        def on_mode_change(event=None):
            sel_txt = cb_mode.get()
            for lbl, key in self.SENSOR_DEMO_MODES:
                if lbl == sel_txt:
                    self.sensor_demo_mode = key
                    break

        cb_mode.bind("<<ComboboxSelected>>", on_mode_change)

        tk.Button(
            f_ctrl,
            text="Quét xong ngay (0s)",
            command=do_flush_all_in_transit,
            bg="#EF6C00",
            fg="white",
            font=("Arial", 8, "bold"),
            padx=9,
            pady=3,
            cursor="hand2"
        ).pack(side=tk.RIGHT)

        # 4. Khung chi tiết dòng đang chọn (BOTTOM trên f_actions)
        f_detail = tk.LabelFrame(win, text=" CHI TIẾT ĐỐI CHIẾU & XỬ LÝ XUNG ĐỘT ", font=("Arial", 9, "bold"), bg="white", fg="#37474F", padx=10, pady=6)
        f_detail.pack(side=tk.BOTTOM, fill=tk.X, padx=12, pady=(4, 8))

        lbl_detail = tk.Label(
            f_detail,
            text="Chọn 1 dòng xe để xem vị trí xếp, cảm biến thực tế và hướng xử lý.",
            font=("Arial", 9),
            bg="white",
            fg="#455A64",
            anchor="w",
            justify="left",
            wraplength=800
        )
        lbl_detail.pack(fill=tk.X)

        # 5. Bảng danh sách Hàng chờ cảm biến (giữa)
        f_table = tk.Frame(win, bg="white", padx=12)
        f_table.pack(fill=tk.BOTH, expand=True, pady=(2, 4))

        cols = ("Ticket", "Plate", "Vehicle", "Assigned", "Actual", "Remaining", "Status")
        tree = ttk.Treeview(f_table, columns=cols, show="headings", height=9)
        col_specs = [
            ("Ticket", "Mã vé", 85),
            ("Plate", "Biển số", 105),
            ("Vehicle", "Loại xe", 115),
            ("Assigned", "Ô đã xếp", 78),
            ("Actual", "Cảm biến báo", 98),
            ("Remaining", "Còn lại", 72),
            ("Status", "Trạng thái đối chiếu", 185),
        ]
        for col_id, col_txt, col_w in col_specs:
            tree.heading(col_id, text=col_txt)
            tree.column(col_id, width=col_w, anchor=tk.CENTER)

        tree.tag_configure("in_transit", background="#FFFDE7", foreground="#E65100")
        tree.tag_configure("ok", background="#E8F5E9", foreground="#1B5E20")
        tree.tag_configure("wrong_slot", background="#FFF3E0", foreground="#E65100")
        tree.tag_configure("wrong_zone", background="#FFEBEE", foreground="#C62828")
        tree.tag_configure("resolved", background="#E3F2FD", foreground="#0D47A1")
        tree.tag_configure("exited", background="#F5F5F5", foreground="#757575")

        sb = ttk.Scrollbar(f_table, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self._sensor_queue_tree = tree

        def update_detail(event=None):
            if not lbl_detail.winfo_exists():
                return
            sel = tree.selection()
            if not sel:
                lbl_detail.config(text="Hiện chưa có xe nào trong hàng chờ cảm biến.", fg="#546E7A")
                return
            entry = next((q for q in self.manager.sensor_queue if q.get("ticket_code") == sel[0]), None)
            if not entry:
                return
            ass_cat = CATEGORY_DISPLAY.get(entry.get("assigned_cat", ""), entry.get("assigned_cat", ""))
            ass_subz = SUBZONE_DISPLAY.get(entry.get("assigned_subzone", ""), entry.get("assigned_subzone", ""))
            act_slot = entry.get("actual_slot") or "Đang quét..."
            act_cat = CATEGORY_DISPLAY.get(entry.get("actual_cat", ""), entry.get("actual_cat", ""))
            act_subz = SUBZONE_DISPLAY.get(entry.get("actual_subzone", ""), entry.get("actual_subzone", ""))
            loc_line = f"• {entry.get('source_label', '')} ({entry.get('entry_time_str', '')}) | Xếp: {entry.get('assigned_slot')} ({ass_cat} - {ass_subz})"
            if entry.get("actual_slot"):
                loc_line += f" -> Thực tế: {act_slot} ({act_cat} - {act_subz})"
            msg_color = "#1B5E20" if entry.get("status") == "OK" else ("#C62828" if entry.get("status") == "WRONG_ZONE" else ("#E65100" if entry.get("status") in ("IN_TRANSIT", "WRONG_SLOT") else "#0D47A1"))
            lbl_detail.config(text=f"{loc_line}\n• {entry.get('reason', '')}", fg=msg_color)

        self._update_sensor_queue_detail = update_detail
        tree.bind("<<TreeviewSelect>>", update_detail)
        tree.bind("<Double-1>", lambda e: do_inspect_selected())
        win.protocol("WM_DELETE_WINDOW", on_close_queue)

        self._refresh_sensor_queue_window()

    def open_single_vehicle_inspector(self, ticket_code: str):
        """
        Cửa sổ Quan sát chi tiết 2 cột (Ô đã xếp vs Cảm biến báo về) cho 1 xe cụ thể.
        Dùng khi bãi vắng hoặc khi thuyết trình muốn trình bày rõ trực quan 1 xe từ Hàng chờ.
        """
        entry = next((q for q in self.manager.sensor_queue if q.get("ticket_code") == ticket_code), None)
        if not entry:
            messagebox.showinfo("Thông báo", f"Không còn dữ liệu hàng chờ cho vé {ticket_code}.", parent=self._sensor_queue_win or self.root)
            return

        win = tk.Toplevel(self.root)
        win.title(f"Giám Sát Cảm Biến Vị Trí Đỗ - Xe {entry.get('license_plate', '')}")
        win.configure(bg="#ECEFF1")
        win.resizable(False, False)
        win.transient(self._sensor_queue_win if (self._sensor_queue_win and self._sensor_queue_win.winfo_exists()) else self.root)

        win_w = 760
        f_banner = tk.Frame(win, bg="#1565C0", pady=10, padx=14)
        f_banner.pack(side=tk.TOP, fill=tk.X)
        lbl_banner_title = tk.Label(f_banner, text="", font=("Arial", 11, "bold"), fg="white", bg="#1565C0")
        lbl_banner_title.pack()
        lbl_banner_sub = tk.Label(
            f_banner,
            text=f"Điều phối: {entry.get('source_label', '')}  |  Thời gian vào bãi: ~2-3 phút (Demo 6s)",
            font=("Arial", 8, "italic"),
            fg="#E3F2FD",
            bg="#1565C0"
        )
        lbl_banner_sub.pack(pady=(2, 0))

        f_bottom = tk.Frame(win, bg="#E0E6EA", padx=14, pady=10, relief="ridge", bd=1)
        f_bottom.pack(side=tk.BOTTOM, fill=tk.X)

        tk.Label(f_bottom, text="Chế độ:", font=("Arial", 8, "bold"), bg="#E0E6EA", fg="#37474F").pack(side=tk.LEFT, padx=(0, 4))
        cb_mode = ttk.Combobox(f_bottom, values=[m[0] for m in self.SENSOR_DEMO_MODES], state="readonly", width=25)
        cur_idx = next((i for i, (_, k) in enumerate(self.SENSOR_DEMO_MODES) if k == self.sensor_demo_mode), 0)
        cb_mode.current(cur_idx)
        cb_mode.pack(side=tk.LEFT, padx=(0, 6))

        btn_rescan = tk.Button(f_bottom, text="Quét lại cảm biến", font=("Arial", 8, "bold"), bg="#546E7A", fg="white", padx=8, pady=4, cursor="hand2")
        btn_rescan.pack(side=tk.LEFT, padx=(0, 8))

        btn_primary = tk.Button(f_bottom, text="Đang chờ cảm biến...", font=("Arial", 9, "bold"), bg="#90A4AE", fg="white", padx=12, pady=4, cursor="hand2")
        btn_primary.pack(side=tk.RIGHT)

        body = tk.Frame(win, bg="#ECEFF1", padx=14, pady=10)
        body.pack(fill=tk.BOTH, expand=True)

        f_car = tk.LabelFrame(body, text=" THÔNG TIN XE VÀO CỔNG ", font=("Arial", 9, "bold"), bg="white", fg="#0D47A1", padx=10, pady=6)
        f_car.pack(fill=tk.X, pady=(0, 8))
        r_car1 = tk.Frame(f_car, bg="white")
        r_car1.pack(fill=tk.X)
        tk.Label(r_car1, text=f"• Biển số: {entry.get('license_plate', '')}", font=("Arial", 10, "bold"), bg="white", fg="#1A237E").pack(side=tk.LEFT, padx=(0, 20))
        tk.Label(r_car1, text=f"• Mã vé: {ticket_code}", font=("Arial", 9, "bold"), bg="white", fg="#2E7D32").pack(side=tk.LEFT, padx=(0, 20))
        tk.Label(r_car1, text=f"• Loại xe: {entry.get('vehicle_type_disp', '')}", font=("Arial", 9), bg="white", fg="#37474F").pack(side=tk.RIGHT)

        f_prog = tk.LabelFrame(body, text=" TRẠNG THÁI DI CHUYỂN & QUÉT CẢM BIẾN Ô ĐỖ ", font=("Arial", 9, "bold"), bg="white", fg="#37474F", padx=10, pady=6)
        f_prog.pack(fill=tk.X, pady=(0, 8))
        f_prog_top = tk.Frame(f_prog, bg="white")
        f_prog_top.pack(fill=tk.X, pady=(0, 4))
        lbl_countdown = tk.Label(f_prog_top, text="", font=("Arial", 9, "bold"), bg="white", fg="#1565C0")
        lbl_countdown.pack(side=tk.LEFT)
        btn_skip_wait = tk.Button(f_prog_top, text="Quét ngay (0s)", font=("Arial", 8, "bold"), bg="#FF9800", fg="white", padx=8, pady=1, cursor="hand2")
        btn_skip_wait.pack(side=tk.RIGHT)

        progress_var = tk.DoubleVar(value=0)
        ttk.Progressbar(f_prog, variable=progress_var, maximum=100, mode="determinate").pack(fill=tk.X, pady=(2, 2))

        f_compare = tk.Frame(body, bg="#ECEFF1")
        f_compare.pack(fill=tk.X, pady=(0, 8))
        f_compare.grid_columnconfigure(0, weight=1, uniform="col")
        f_compare.grid_columnconfigure(1, weight=1, uniform="col")

        f_left = tk.LabelFrame(f_compare, text=" Ô ĐÃ XẾP TẠI CỔNG ", font=("Arial", 9, "bold"), bg="white", fg="#1565C0", padx=10, pady=8)
        f_left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        lbl_ass_slot = tk.Label(f_left, text=entry.get("assigned_slot", ""), font=("Arial", 20, "bold"), bg="#E3F2FD", fg="#0D47A1", pady=6, relief="groove", bd=1)
        lbl_ass_slot.pack(fill=tk.X, pady=(0, 6))
        lbl_ass_cat = tk.Label(f_left, text="", font=("Arial", 9), bg="white", fg="#212121", anchor="w")
        lbl_ass_cat.pack(fill=tk.X)
        lbl_ass_subz = tk.Label(f_left, text="", font=("Arial", 9), bg="white", fg="#212121", anchor="w")
        lbl_ass_subz.pack(fill=tk.X)
        lbl_ass_stype = tk.Label(f_left, text="", font=("Arial", 8, "italic"), bg="white", fg="#546E7A", anchor="w")
        lbl_ass_stype.pack(fill=tk.X)

        f_right = tk.LabelFrame(f_compare, text=" CẢM BIẾN Ô ĐỖ BÁO VỀ ", font=("Arial", 9, "bold"), bg="white", fg="#455A64", padx=10, pady=8)
        f_right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        lbl_actual_slot = tk.Label(f_right, text="ĐANG QUÉT...", font=("Arial", 20, "bold"), bg="#ECEFF1", fg="#607D8B", pady=6, relief="groove", bd=1)
        lbl_actual_slot.pack(fill=tk.X, pady=(0, 6))
        lbl_actual_cat = tk.Label(f_right, text="", font=("Arial", 9), bg="white", fg="#546E7A", anchor="w")
        lbl_actual_cat.pack(fill=tk.X)
        lbl_actual_subz = tk.Label(f_right, text="", font=("Arial", 9), bg="white", fg="#546E7A", anchor="w")
        lbl_actual_subz.pack(fill=tk.X)
        lbl_actual_stype = tk.Label(f_right, text="", font=("Arial", 8, "italic"), bg="white", fg="#546E7A", anchor="w")
        lbl_actual_stype.pack(fill=tk.X)

        f_result = tk.LabelFrame(body, text=" KẾT QUẢ ĐỐI CHIẾU & XỬ LÝ SƠ ĐỒ ", font=("Arial", 9, "bold"), bg="white", fg="#37474F", padx=10, pady=8)
        f_result.pack(fill=tk.BOTH, expand=True)
        lbl_res_title = tk.Label(f_result, text="", font=("Arial", 10, "bold"), bg="white", fg="#1565C0", anchor="w")
        lbl_res_title.pack(fill=tk.X)
        lbl_res_detail = tk.Label(f_result, text="", font=("Arial", 9), bg="white", fg="#455A64", anchor="w", justify="left", wraplength=690)
        lbl_res_detail.pack(fill=tk.X, pady=(4, 2))

        sync_id_holder = {"tid": None}

        def get_selected_mode_key():
            sel_txt = cb_mode.get()
            for lbl, key in self.SENSOR_DEMO_MODES:
                if lbl == sel_txt:
                    return key
            return "random"

        def close_inspector():
            if sync_id_holder["tid"]:
                try:
                    win.after_cancel(sync_id_holder["tid"])
                except Exception:
                    pass
                sync_id_holder["tid"] = None
            try:
                win.destroy()
            except Exception:
                pass

        def do_skip_wait():
            self.manager.complete_sensor_scan_for_entry(ticket_code, mode=get_selected_mode_key())
            self._sync_ui_after_sensor_change()
            render_from_queue()

        def do_rescan():
            self.manager.rescan_queue_entry(ticket_code, mode=get_selected_mode_key())
            self._sync_ui_after_sensor_change()
            render_from_queue()

        def do_relocate():
            ok, msg = self.manager.resolve_queue_entry(ticket_code)
            if not ok:
                messagebox.showerror("Không thể cập nhật", msg, parent=win)
                return
            cur_e = next((q for q in self.manager.sensor_queue if q.get("ticket_code") == ticket_code), None)
            target_sid = cur_e.get("actual_slot") if cur_e else None
            self._sync_ui_after_sensor_change(jump_to_slot=target_sid)
            close_inspector()
            messagebox.showinfo("Đã Cập Nhật Sơ Đồ", msg, parent=self._sensor_queue_win or self.root)

        def render_from_queue():
            if not win.winfo_exists():
                return
            cur = next((q for q in self.manager.sensor_queue if q.get("ticket_code") == ticket_code), None)
            if not cur:
                close_inspector()
                return

            ass_sid = cur.get("assigned_slot", "")
            ass_cat = cur.get("assigned_cat", "")
            ass_subz = cur.get("assigned_subzone", "")
            ass_obj = self.manager.slots.get(ass_sid)
            ass_stype_lbl = SLOT_TYPE_MAP.get(ass_obj.slot_type, "") if ass_obj else ""
            lbl_ass_slot.config(text=ass_sid)
            lbl_ass_cat.config(text=f"Khu vực: {CATEGORY_DISPLAY.get(ass_cat, ass_cat)}")
            lbl_ass_subz.config(text=f"Phân khu: {SUBZONE_DISPLAY.get(ass_subz, ass_subz)}")
            lbl_ass_stype.config(text=f"Loại ô: {ass_stype_lbl}")

            st = cur.get("status", "IN_TRANSIT")
            act_sid = cur.get("actual_slot") or "ĐANG QUÉT..."
            act_cat = cur.get("actual_cat") or ""
            act_subz = cur.get("actual_subzone") or ""
            act_obj = self.manager.slots.get(act_sid) if cur.get("actual_slot") else None
            act_stype_lbl = SLOT_TYPE_MAP.get(act_obj.slot_type, "") if act_obj else "Đang chờ tín hiệu..."

            if st == "IN_TRANSIT":
                rem_s = float(cur.get("remaining_sec", 0.0))
                tot_s = max(1.0, float(cur.get("total_sec", 6.0)))
                progress_var.set(min(99.0, max(0.0, ((tot_s - rem_s) / tot_s) * 100.0)))
                f_banner.config(bg="#1565C0")
                lbl_banner_title.config(text="XE ĐANG VÀO BÃI — CHỜ CẢM BIẾN", bg="#1565C0")
                lbl_banner_sub.config(bg="#1565C0", fg="#E3F2FD")
                lbl_countdown.config(text=f"Xe đang vào bãi... Còn {rem_s:.1f}s (cảm biến đang quét)", fg="#1565C0")
                lbl_actual_slot.config(text="ĐANG QUÉT...", bg="#ECEFF1", fg="#607D8B")
                lbl_actual_cat.config(text="Khu vực: Đang chờ tín hiệu...", fg="#546E7A")
                lbl_actual_subz.config(text="Phân khu: Đang chờ tín hiệu...", fg="#546E7A")
                lbl_actual_stype.config(text="Loại ô: Đang chờ tín hiệu...", fg="#546E7A")
                f_right.config(fg="#455A64")
                lbl_res_title.config(text="Đang chờ cảm biến xác nhận vị trí đỗ...", fg="#1565C0")
                lbl_res_detail.config(text=cur.get("reason", ""), fg="#455A64")
                btn_skip_wait.config(state="normal")
                btn_rescan.config(state="disabled")
                btn_primary.config(text="Đang chờ cảm biến...", bg="#90A4AE", state="disabled", command=lambda: None)
                sync_id_holder["tid"] = win.after(200, render_from_queue)
                return

            progress_var.set(100)
            btn_skip_wait.config(state="disabled")
            btn_rescan.config(state="disabled" if st in ("RESOLVED", "EXITED") else "normal")
            lbl_actual_cat.config(text=f"Khu vực: {CATEGORY_DISPLAY.get(act_cat, act_cat)}", fg="#212121")
            lbl_actual_subz.config(text=f"Phân khu: {SUBZONE_DISPLAY.get(act_subz, act_subz)}", fg="#212121")
            lbl_actual_stype.config(text=f"Loại ô: {act_stype_lbl}", fg="#455A64")

            if st in ("OK", "RESOLVED", "EXITED"):
                bg_ok = "#2E7D32" if st == "OK" else "#1565C0"
                f_banner.config(bg=bg_ok)
                lbl_banner_title.config(
                    text="XÁC NHẬN: XE ĐÃ ĐỖ ĐÚNG Ô CHỈ ĐỊNH" if st == "OK" else "SƠ ĐỒ ĐÃ ĐỒNG BỘ HOÀN TẤT",
                    bg=bg_ok
                )
                lbl_banner_sub.config(bg=bg_ok, fg="#E8F5E9")
                lbl_countdown.config(text="Cảm biến đã xác nhận đúng vị trí!", fg=bg_ok)
                lbl_actual_slot.config(text=act_sid, bg="#E8F5E9", fg=bg_ok)
                f_right.config(fg=bg_ok)
                lbl_res_title.config(text="TRẠNG THÁI: ĐÃ ĐỒNG BỘ SƠ ĐỒ 2D", fg=bg_ok)
                lbl_res_detail.config(text=cur.get("reason", ""), fg="#1B5E20")
                btn_primary.config(text=f"Đóng (Ô {act_sid})", bg=bg_ok, state="normal", command=close_inspector)
            elif st == "WRONG_SLOT":
                f_banner.config(bg="#E65100")
                lbl_banner_title.config(text="CẢNH BÁO: XE ĐỖ LỆCH Ô!", bg="#E65100")
                lbl_banner_sub.config(bg="#E65100", fg="#FFF3E0")
                lbl_countdown.config(text="Cảm biến phát hiện xe đỗ lệch sang ô khác!", fg="#E65100")
                lbl_actual_slot.config(text=act_sid, bg="#FFF3E0", fg="#E65100")
                f_right.config(fg="#E65100")
                lbl_res_title.config(text=f"ĐỖ SAI Ô: Xếp {ass_sid} -> Cảm biến báo {act_sid}", fg="#E65100")
                lbl_res_detail.config(
                    text=f"{cur.get('reason', '')}\nNhấn 'Cập nhật sơ đồ' bên dưới để đồng bộ vị trí {ass_sid} -> {act_sid}.",
                    fg="#BF360C"
                )
                btn_primary.config(text=f"Cập nhật sơ đồ ({ass_sid} -> {act_sid})", bg="#E65100", state="normal", command=do_relocate)
            else:
                f_banner.config(bg="#C62828")
                lbl_banner_title.config(text="CẢNH BÁO: XE ĐỖ SAI BÃI!", bg="#C62828")
                lbl_banner_sub.config(bg="#C62828", fg="#FFEBEE")
                lbl_countdown.config(text="Cảm biến phát hiện xe đỗ sai bãi / sai quy định!", fg="#C62828")
                lbl_actual_slot.config(text=act_sid, bg="#FFEBEE", fg="#C62828")
                f_right.config(fg="#C62828")
                lbl_res_title.config(text=f"SAI VỊ TRÍ: Xếp {ass_sid} -> Cảm biến báo {act_sid}", fg="#C62828")
                lbl_res_detail.config(
                    text=f"{cur.get('reason', '')}\nNhấn 'Cập nhật sơ đồ' bên dưới để chuyển vị trí {ass_sid} -> {act_sid}.",
                    fg="#B71C1C"
                )
                btn_primary.config(text=f"Cập nhật sơ đồ ({ass_sid} -> {act_sid})", bg="#C62828", state="normal", command=do_relocate)

        btn_skip_wait.config(command=do_skip_wait)
        btn_rescan.config(command=do_rescan)
        win.protocol("WM_DELETE_WINDOW", close_inspector)

        render_from_queue()
        win.update_idletasks()
        self.root.update_idletasks()
        req_h = max(530, win.winfo_reqheight() + 18)
        rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
        rw, rh = self.root.winfo_width(), self.root.winfo_height()
        x = max(10, rx + (rw - win_w) // 2)
        y = max(10, ry + (rh - req_h) // 2)
        win.geometry(f"{win_w}x{req_h}+{x}+{y}")

    def update_license_plate(self):
        """Chức năng Update (Chữ 'U' trong CRUD): Cửa sổ Modal căn giữa chính xác màn hình"""
        win = tk.Toplevel(self.root)
        win.title("Sửa Thông Tin Biển Số Xe")
        win.configure(bg="#ECEFF1")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()
        
        # Căn giữa chính xác theo cửa sổ chính self.root
        w, h = 460, 320
        self.root.update_idletasks()
        rx = self.root.winfo_rootx()
        ry = self.root.winfo_rooty()
        rw = self.root.winfo_width()
        rh = self.root.winfo_height()
        x = max(10, rx + (rw - w) // 2)
        y = max(10, ry + (rh - h) // 2)
        win.geometry(f"{w}x{h}+{x}+{y}")

        tk.Label(win, text="CẬP NHẬT BIỂN SỐ XE", font=("Arial", 13, "bold"), bg="#ECEFF1", fg="#0D47A1").pack(pady=(15, 10))

        frame_form = tk.Frame(win, bg="#ECEFF1")
        frame_form.pack(fill=tk.BOTH, expand=True, padx=30)

        tk.Label(frame_form, text="1. Vị trí ô đỗ cần sửa (VD: SA_01, T1_01, B1_01):", font=("Arial", 10, "bold"), bg="#ECEFF1", fg="#37474F").pack(anchor="w")
        ent_slot = tk.Entry(frame_form, font=("Arial", 12), justify="center")
        ent_slot.pack(fill=tk.X, pady=(2, 6))
        ent_slot.focus()

        lbl_slot_info = tk.Label(frame_form, text="Nhập mã ô đỗ để kiểm tra xe đang đỗ", font=("Arial", 9, "italic"), bg="#ECEFF1", fg="#546E7A")
        lbl_slot_info.pack(anchor="w", pady=(0, 10))

        tk.Label(frame_form, text="2. Biển số xe mới (VD: 41A-872.51 hoặc 59P1-123.45):", font=("Arial", 10, "bold"), bg="#ECEFF1", fg="#37474F").pack(anchor="w")
        ent_new_plate = tk.Entry(frame_form, font=("Arial", 12), justify="center")
        ent_new_plate.pack(fill=tk.X, pady=(2, 10))

        def on_slot_key(event=None):
            raw = ent_slot.get().strip().upper()
            sid = self.manager.normalize_slot_id(raw)
            slot = self.manager.slots.get(sid)
            if slot:
                cat, subz = self.manager.get_slot_location(sid)
                if slot.is_occupied:
                    lbl_slot_info.config(text=f"- Ô {sid} ({subz}): Xe [{slot.current_vehicle.license_plate}] - {slot.current_vehicle.__class__.__name__}", fg="#2E7D32")
                else:
                    lbl_slot_info.config(text=f"- Ô {sid} ({subz}): Hiện đang TRỐNG, không có xe!", fg="#D32F2F")
            else:
                if raw:
                    lbl_slot_info.config(text=f"- Ô '{raw}' không hợp lệ trên sơ đồ!", fg="#C2185B")
                else:
                    lbl_slot_info.config(text="Nhập mã ô đỗ để kiểm tra xe đang đỗ", fg="#546E7A")

        ent_slot.bind("<KeyRelease>", on_slot_key)

        def save_changes(event=None):
            raw_sid = ent_slot.get().strip().upper()
            if not raw_sid:
                return messagebox.showwarning("Thiếu dữ liệu", "Vui lòng nhập vị trí ô đỗ!", parent=win)
            sid = self.manager.normalize_slot_id(raw_sid)
            slot = self.manager.slots.get(sid)
            if not slot:
                return messagebox.showerror("Lỗi", f"Vị trí ô đỗ '{raw_sid}' không tồn tại!", parent=win)
            if not slot.is_occupied:
                return messagebox.showinfo("Thông báo", f"Ô đỗ '{sid}' hiện đang trống, không có xe nào để sửa!", parent=win)

            new_plate = ent_new_plate.get().strip().upper()
            if not new_plate:
                return messagebox.showwarning("Thiếu dữ liệu", "Vui lòng nhập biển số xe mới!", parent=win)

            if not DataValidator.check_plate(new_plate):
                return messagebox.showerror("Lỗi Regex", "Biển số sai định dạng!\nQuy tắc: 2 số + 1 chữ + '-' + 3/4 số.\nVí dụ: 41A-872.51 hoặc 59P1-123.45", parent=win)

            old_plate = slot.current_vehicle.license_plate
            if new_plate != old_plate:
                existing_sid = self.manager.search_vehicle(new_plate)
                if existing_sid and existing_sid != sid:
                    return messagebox.showerror("Lỗi Trùng Biển Số", f"Biển số '{new_plate}' hiện đang thuộc về một xe khác tại ô '{existing_sid}'!", parent=win)

            slot.current_vehicle.license_plate = new_plate
            self.manager.save_state()
            self.update_treeview()
            
            cat, subz = self.manager.get_slot_location(sid)
            self.select_category(cat)
            self.select_subzone(subz)
            self.draw_floor()

            win.destroy()
            messagebox.showinfo("Thành công", f"Đã cập nhật biển số xe tại ô {sid} ({CATEGORY_DISPLAY.get(cat, cat)} - {SUBZONE_DISPLAY.get(subz, subz)}):\n- Cũ: {old_plate}\n- Mới: {new_plate}")

        btn_box = tk.Frame(win, bg="#ECEFF1")
        btn_box.pack(fill=tk.X, padx=30, pady=(0, 20))

        tk.Button(btn_box, text="HỦY BỎ", bg="#78909C", fg="white", font=("Arial", 10, "bold"), width=12, command=win.destroy).pack(side=tk.LEFT)
        tk.Button(btn_box, text="LƯU CẬP NHẬT", bg="#1976D2", fg="white", font=("Arial", 10, "bold"), width=18, command=save_changes).pack(side=tk.RIGHT)

        win.bind('<Return>', save_changes)

    def show_occupied_slot_dialog(self, slot_id: str, slot_data, cat_disp: str, subz_disp: str):
        car = slot_data.current_vehicle
        if not car:
            return
        vtype_name = getattr(car, '__class__', None).__name__ if car else ""
        vtype_disp = VEHICLE_TYPE_MAP.get(vtype_name, vtype_name)

        dlg = tk.Toplevel(self.root)
        dlg.title(f"Thông tin ô {slot_id}")
        dlg.configure(bg="#F0F0F0")
        dlg.resizable(False, False)
        dlg.transient(self.root)
        dlg.grab_set()

        exp_sid = getattr(car, "expected_slot", "")
        p_status = getattr(car, "parking_status", "OK")
        has_extra_note = (bool(exp_sid and exp_sid != slot_id) or p_status in ("IN_TRANSIT", "WRONG_PENDING"))
        w, h = 420, 225 if has_extra_note else 195
        self.root.update_idletasks()
        rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
        rw, rh = self.root.winfo_width(), self.root.winfo_height()
        x = max(10, rx + (rw - w) // 2)
        y = max(10, ry + (rh - h) // 2)
        dlg.geometry(f"{w}x{h}+{x}+{y}")

        # Khung nội dung chính màu trắng giống Windows MessageBox
        f_main = tk.Frame(dlg, bg="white", padx=16, pady=14)
        f_main.pack(fill=tk.BOTH, expand=True)

        # Icon tròn màu xanh dương chữ 'i' giống ảnh giao diện
        canvas_icon = tk.Canvas(f_main, width=38, height=38, bg="white", highlightthickness=0)
        canvas_icon.pack(side=tk.LEFT, anchor="n", padx=(0, 14), pady=4)
        canvas_icon.create_oval(2, 2, 36, 36, fill="#0288D1", outline="#0288D1")
        canvas_icon.create_text(19, 19, text="i", fill="white", font=("Times New Roman", 18, "bold", "italic"))

        # Khung văn bản chi tiết bên phải
        f_info = tk.Frame(f_main, bg="white")
        f_info.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        lbl_loc = tk.Label(f_info, text=f"Vị trí: {cat_disp} - {subz_disp} (Ô {slot_id})", font=("Segoe UI", 9), bg="white", fg="#212121", anchor="w")
        lbl_loc.pack(fill=tk.X)

        lbl_hdr = tk.Label(f_info, text="Xe đang đỗ:", font=("Segoe UI", 9), bg="white", fg="#212121", anchor="w")
        lbl_hdr.pack(fill=tk.X, pady=(2, 0))

        # Dòng Biển số: bình thường là Label, khi bấm 'Chỉnh sửa' chuyển thành Entry
        f_plate_row = tk.Frame(f_info, bg="white")
        f_plate_row.pack(fill=tk.X, pady=(1, 1))

        lbl_plate_pfx = tk.Label(f_plate_row, text="- Biển số: ", font=("Segoe UI", 9), bg="white", fg="#212121")
        lbl_plate_pfx.pack(side=tk.LEFT)

        lbl_plate_val = tk.Label(f_plate_row, text=car.license_plate, font=("Segoe UI", 9, "bold"), bg="white", fg="#0D47A1")
        lbl_plate_val.pack(side=tk.LEFT)

        ent_plate = tk.Entry(f_plate_row, font=("Segoe UI", 9, "bold"), width=16)

        lbl_ticket = tk.Label(f_info, text=f"- Mã vé: {car.ticket_code}", font=("Segoe UI", 9), bg="white", fg="#212121", anchor="w")
        lbl_ticket.pack(fill=tk.X)

        lbl_vtype = tk.Label(f_info, text=f"- Loại xe: {vtype_disp}", font=("Segoe UI", 9), bg="white", fg="#212121", anchor="w")
        lbl_vtype.pack(fill=tk.X)

        if p_status == "IN_TRANSIT":
            tk.Label(
                f_info,
                text="- Trạng thái: Xe đang vào ô (cảm biến đang quét...)",
                font=("Segoe UI", 8, "bold"),
                bg="white",
                fg="#E65100",
                anchor="w"
            ).pack(fill=tk.X, pady=(2, 0))
        elif p_status == "WRONG_PENDING":
            tk.Label(
                f_info,
                text="- Cảnh báo: Cảm biến phát hiện đỗ SAI Ô — Mở mục 'Cảm biến' để cập nhật!",
                font=("Segoe UI", 8, "bold"),
                bg="white",
                fg="#C62828",
                anchor="w"
            ).pack(fill=tk.X, pady=(2, 0))
        elif exp_sid and exp_sid != slot_id:
            warn_color = "#C62828" if p_status == "WRONG_ZONE" else "#E65100"
            warn_prefix = "SAI BÃI" if p_status == "WRONG_ZONE" else "Đổi từ ô cũ"
            tk.Label(
                f_info,
                text=f"- Cảnh báo ({warn_prefix}): Xếp {exp_sid} -> Đỗ {slot_id}",
                font=("Segoe UI", 8, "bold"),
                bg="white",
                fg=warn_color,
                anchor="w"
            ).pack(fill=tk.X, pady=(2, 0))

        # Khung nút đáy: Nút 'Chỉnh sửa' nằm bên trái, đối xứng với 'OK' nằm bên phải
        f_btn = tk.Frame(dlg, bg="#F0F0F0", padx=16, pady=10)
        f_btn.pack(side=tk.BOTTOM, fill=tk.X)

        is_editing = [False]

        def switch_to_edit():
            is_editing[0] = True
            dlg.title(f"Chỉnh sửa biển số - Ô {slot_id}")
            lbl_plate_val.pack_forget()
            ent_plate.delete(0, tk.END)
            ent_plate.insert(0, car.license_plate)
            ent_plate.pack(side=tk.LEFT)
            ent_plate.focus_set()
            ent_plate.select_range(0, tk.END)

            btn_action.config(text="Lưu", bg="#2E7D32", fg="white", font=("Segoe UI", 9, "bold"), command=save_edit)
            btn_cancel_ok.config(text="Hủy", command=cancel_edit)

        def cancel_edit():
            is_editing[0] = False
            dlg.title(f"Thông tin ô {slot_id}")
            ent_plate.pack_forget()
            lbl_plate_val.config(text=car.license_plate)
            lbl_plate_val.pack(side=tk.LEFT)

            btn_action.config(text="Chỉnh sửa", bg="#1976D2", fg="white", font=("Segoe UI", 9, "bold"), command=switch_to_edit)
            btn_cancel_ok.config(text="OK", command=dlg.destroy)

        def save_edit(event=None):
            new_plate = ent_plate.get().strip().upper()
            if not new_plate:
                messagebox.showwarning("Thiếu dữ liệu", "Vui lòng nhập biển số xe!", parent=dlg)
                ent_plate.focus_set()
                return

            if not DataValidator.check_plate(new_plate):
                messagebox.showerror("Lỗi định dạng", "Biển số sai định dạng!\nQuy tắc: 2 số + 1 chữ + '-' + 3/4 số.\nVí dụ: 41A-872.51 hoặc 59P1-123.45", parent=dlg)
                ent_plate.focus_set()
                return

            old_plate = car.license_plate
            if new_plate != old_plate:
                existing_sid = self.manager.search_vehicle(new_plate)
                if existing_sid and existing_sid != slot_id:
                    messagebox.showerror("Lỗi trùng biển số", f"Biển số '{new_plate}' hiện đang thuộc về một xe khác tại ô '{existing_sid}'!", parent=dlg)
                    ent_plate.focus_set()
                    return

            car.license_plate = new_plate
            self.manager.save_state()
            self.draw_floor()
            self.update_treeview()
            if hasattr(self, 'live_stats'):
                self.live_stats.update_stats()

            JSONHandler.log_audit(f"Chỉnh sửa biển số xe tại ô {slot_id}: {old_plate} -> {new_plate}")

            dlg.destroy()
            messagebox.showinfo("Thành công", f"Đã cập nhật biển số xe tại ô {slot_id}:\n- Biển số cũ: {old_plate}\n- Biển số mới: {new_plate}")

        ent_plate.bind("<Return>", save_edit)
        dlg.bind("<Escape>", lambda e: cancel_edit() if is_editing[0] else dlg.destroy())

        btn_action = tk.Button(f_btn, text="Chỉnh sửa", font=("Segoe UI", 9, "bold"), bg="#1976D2", fg="white", relief="raised", padx=14, pady=3, cursor="hand2", command=switch_to_edit)
        btn_action.pack(side=tk.LEFT)

        btn_cancel_ok = tk.Button(f_btn, text="OK", font=("Segoe UI", 9), width=8, pady=3, bg="#FFFFFF", fg="#212121", relief="groove", cursor="hand2", command=dlg.destroy)
        btn_cancel_ok.pack(side=tk.RIGHT)

    def handle_slot_click(self, slot_id):
        slot_id = self.manager.normalize_slot_id(slot_id)
        slot_data = self.manager.slots.get(slot_id)
        if not slot_data:
            return
            
        plate = self.entry_plate.get().strip().upper()
        cat, subz = self.manager.get_slot_location(slot_id)
        cat_disp = CATEGORY_DISPLAY.get(cat, cat)
        subz_disp = SUBZONE_DISPLAY.get(subz, subz)
        
        if slot_data.is_occupied:
            self.show_occupied_slot_dialog(slot_id, slot_data, cat_disp, subz_disp)
            return

        reserved_q = self.manager.get_pending_sensor_reservation(slot_id)
        if reserved_q:
            messagebox.showwarning(
                "Ô Đang Khóa Cảm Biến",
                f"Ô {slot_id} đang có xe {reserved_q.get('license_plate')} đỗ nhầm "
                f"(xếp ban đầu ở {reserved_q.get('assigned_slot')}) chờ xác nhận.\n\n"
                f"Mở 'Cảm biến' trên thanh công cụ để cập nhật vị trí trước khi xếp xe mới."
            )
            return

        if not plate:
            stype_disp = SLOT_TYPE_MAP.get(slot_data.slot_type, slot_data.slot_type)
            messagebox.showinfo(f"Ô {slot_id}", f"Vị trí: {cat_disp} - {subz_disp}\nÔ đang TRỐNG ({stype_disp}).\nNhập biển số bên phải rồi click ô này để xếp thủ công.")
            return
            
        if not DataValidator.check_plate(plate):
            return messagebox.showerror("Lỗi định dạng", "Biển số sai định dạng!\nVí dụ: 41A-872.51")

        existing_slot = self.manager.search_vehicle(plate)
        if existing_slot:
            ex_cat, ex_subz = self.manager.get_slot_location(existing_slot)
            return messagebox.showerror("Trùng biển số", f"Xe {plate} đang đỗ tại {CATEGORY_DISPLAY.get(ex_cat, ex_cat)} - {SUBZONE_DISPLAY.get(ex_subz, ex_subz)} (Ô {existing_slot}).\nKhông thể check-in trùng!")

        manual = self.combo_type.get()
        if manual == "Tự động (Dùng AI)":
            try:
                l_v = float(self.entry_length.get())
                w_v = float(self.entry_width.get())
                if l_v < 2500 and w_v < 1000:
                    car_type = "Motorbike"
                else:
                    car_type = self.ai_model.predict(l_v, w_v)
                    if car_type == "LuxuryCar" or (l_v >= 4700 and w_v >= 1850):
                        car_type = "LuxuryCar"
            except Exception:
                car_type = "StandardCar"
        else:
            if "sang" in manual.lower() or "vip" in manual.lower() or "luxury" in manual.lower():
                car_type = "LuxuryCar"
            elif "Xe máy" in manual or "Xe may" in manual:
                car_type = "Motorbike"
            elif "nhỏ" in manual or "nho" in manual:
                car_type = "MiniCar"
            elif "tiêu chuẩn" in manual or "tieu chuan" in manual:
                car_type = "StandardCar"
            else:
                car_type = "LargeCar"

        if slot_data.slot_type == "vip":
            if car_type != "LuxuryCar" and not self.var_vip.get():
                return messagebox.showerror("Lỗi", "Ô này là ô VIP, chỉ dành riêng cho Xe sang VIP hoặc khách có yêu cầu VIP!")

        if "Xe May" in subz or cat == "Nha Tang":
            if car_type != "Motorbike":
                return messagebox.showerror("Lỗi", "Khu vực này chỉ dành riêng cho xe máy!")
        elif "O To" in subz or cat == "Tang Ham":
            if car_type == "Motorbike":
                return messagebox.showerror("Lỗi", "Khu vực này chỉ dành riêng cho ô tô!")

        if car_type == "MiniCar": vehicle = MiniCar(plate)
        elif car_type == "StandardCar": vehicle = StandardCar(plate)
        elif car_type == "LargeCar": vehicle = LargeCar(plate)
        elif car_type == "LuxuryCar": vehicle = LuxuryCar(plate)
        else: vehicle = Motorbike(plate)

        try:
            vehicle.length = float(self.entry_length.get())
            vehicle.width = float(self.entry_width.get())
        except Exception:
            pass

        if self.manager.check_in(vehicle, slot_id, queue_mode=True, source_label="Xếp chỗ Thủ công (Chọn trên sơ đồ)"):
            self._sync_ui_after_sensor_change()
            self.entry_plate.delete(0, tk.END)
            self.entry_plate.focus_set()
            self.var_vip.set(False)
        else:
            messagebox.showerror("Lỗi", "Không thể đỗ vào ô này hoặc ô đang bị khóa cảm biến!")

    def handle_checkout(self):
        """Trạm thu phí cổng ra (Quét thẻ / Camera ANPR)"""
        import time

        win = tk.Toplevel(self.root)
        win.title("Trạm Thu Phí & Quét Thẻ Ra (ANPR)")
        
        kiosk_width = 840
        kiosk_height = 620
        self.root.update_idletasks()
        rx = self.root.winfo_rootx()
        ry = self.root.winfo_rooty()
        rw = self.root.winfo_width()
        rh = self.root.winfo_height()
        x = max(10, rx + (rw - kiosk_width) // 2)
        y = max(10, ry + (rh - kiosk_height) // 2)
        win.geometry(f"{kiosk_width}x{kiosk_height}+{x}+{y}")
        win.resizable(False, False)
        win.config(bg="#ECEFF1")
        win.transient(self.root) 
        win.grab_set()           
        win.focus_force()        

        # 1. Header Banner
        header = tk.Frame(win, bg="#0D47A1", height=50)
        header.pack(fill=tk.X)
        tk.Label(header, text="TRẠM THU PHÍ & KIỂM SOÁT CỔNG RA", 
                 font=("Arial", 12, "bold"), fg="white", bg="#0D47A1").pack(pady=(6, 1))
        tk.Label(header, text="Quét thẻ / Nhận diện biển số - Tính phí tự động & Xác thực HMAC-SHA256", 
                 font=("Arial", 9), fg="#BBDEFB", bg="#0D47A1").pack(pady=(0, 6))

        # 2. Main 2-column container
        container = tk.Frame(win, bg="#ECEFF1", padx=10, pady=8)
        container.pack(fill=tk.BOTH, expand=True)

        current_preview = [None]
        active_list = self.manager.get_active_vehicles()

        # ================= CỘT TRÁI: QUÉT THẺ & CAMERA ANPR =================
        left_col = tk.LabelFrame(container, text=" 1. QUÉT THẺ & CAMERA CỔNG RA ", 
                                 font=("Arial", 10, "bold"), bg="white", fg="#0D47A1", padx=10, pady=8)
        left_col.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 6))

        # 2.1 Màn hình Camera quang học giả lập
        canvas_cam = tk.Canvas(left_col, bg="#101820", height=135, highlightthickness=1, highlightbackground="#37474F")
        canvas_cam.pack(fill=tk.X, pady=(0, 6))

        def draw_camera_idle(msg="Đang chờ xe tiến vào vùng quét..."):
            canvas_cam.delete("all")
            w, h = 360, 135
            canvas_cam.create_line(0, h/2, w, h/2, fill="#263238", dash=(2, 4))
            canvas_cam.create_line(w/2, 0, w/2, h, fill="#263238", dash=(2, 4))
            canvas_cam.create_text(w/2, h/2 - 10, text="[CAMERA CỔNG RA - CHẾ ĐỘ CHỜ]", font=("Consolas", 10, "bold"), fill="#78909C")
            canvas_cam.create_text(w/2, h/2 + 15, text=msg, font=("Arial", 8), fill="#546E7A")

        def draw_camera_scan(plate_text: str):
            canvas_cam.delete("all")
            w, h = 360, 135
            bx1, by1, bx2, by2 = 50, 25, 310, 105
            canvas_cam.create_rectangle(bx1, by1, bx2, by2, outline="#00E676", width=2)
            l = 12
            canvas_cam.create_line(bx1, by1, bx1+l, by1, fill="#00E676", width=4)
            canvas_cam.create_line(bx1, by1, bx1, by1+l, fill="#00E676", width=4)
            canvas_cam.create_line(bx2, by1, bx2-l, by1, fill="#00E676", width=4)
            canvas_cam.create_line(bx2, by1, bx2, by1+l, fill="#00E676", width=4)
            canvas_cam.create_line(bx1, by2, bx1+l, by2, fill="#00E676", width=4)
            canvas_cam.create_line(bx1, by2, bx1, by2-l, fill="#00E676", width=4)
            canvas_cam.create_line(bx2, by2, bx2-l, by2, fill="#00E676", width=4)
            canvas_cam.create_line(bx2, by2, bx2, by2-l, fill="#00E676", width=4)
            canvas_cam.create_text(bx1 + 4, by1 - 8, text="ANPR: AUTO_MATCH", font=("Consolas", 7, "bold"), fill="#00E676", anchor="w")
            canvas_cam.create_text(w/2, h/2 - 2, text=plate_text, font=("Arial", 16, "bold"), fill="#FFFFFF")
            canvas_cam.create_text(w/2, h/2 + 22, text="NHẬN DIỆN XE HỢP LỆ", font=("Arial", 7, "bold"), fill="#69F0AE")

        # Telemetry panel
        f_tele = tk.Frame(left_col, bg="#ECEFF1", relief="groove", bd=1, padx=6, pady=4)
        f_tele.pack(fill=tk.X, pady=(0, 8))
        lbl_tele_fps = tk.Label(f_tele, text="FPS: 30", font=("Consolas", 8, "bold"), bg="#ECEFF1", fg="#37474F")
        lbl_tele_fps.pack(side=tk.LEFT, padx=3)
        lbl_tele_lat = tk.Label(f_tele, text="| Độ trễ: 13.8 ms", font=("Consolas", 8, "bold"), bg="#ECEFF1", fg="#0277BD")
        lbl_tele_lat.pack(side=tk.LEFT, padx=3)
        lbl_tele_conf = tk.Label(f_tele, text="| Độ tin cậy AI: 99.4%", font=("Consolas", 8, "bold"), bg="#ECEFF1", fg="#2E7D32")
        lbl_tele_conf.pack(side=tk.LEFT, padx=3)

        # 2.2 Dropdown danh sách xe đang đỗ trong bãi
        tk.Label(left_col, text="Chọn xe đang đỗ:", 
                 font=("Arial", 9, "bold"), bg="white", fg="#37474F").pack(anchor="w", pady=(2, 2))
        
        combo_cars = ttk.Combobox(left_col, font=("Arial", 9), state="readonly")
        if active_list:
            combo_cars["values"] = [c["display_text"] for c in active_list]
            combo_cars.current(0)
        else:
            combo_cars["values"] = ["[Bãi xe trống]"]
            combo_cars.current(0)
        combo_cars.pack(fill=tk.X, pady=(0, 8))

        # 2.3 Nút bấm mô phỏng quét thẻ / camera xe ra
        def simulate_anpr_exit():
            fresh_active = self.manager.get_active_vehicles()
            if not fresh_active:
                return messagebox.showinfo("Thông báo", "Bãi xe đang trống! Hãy check-in xe vào trước.", parent=win)
            
            chosen = random.choice(fresh_active)
            canvas_cam.delete("all")
            canvas_cam.create_text(180, 65, text="ĐANG QUÉT BIỂN SỐ...", font=("Consolas", 12, "bold"), fill="#FFEB3B")
            win.update()
            time.sleep(0.15)
            load_vehicle_by_plate(chosen["license_plate"])

        btn_sim_anpr = tk.Button(left_col, text="GIẢ LẬP QUÉT THẺ / CAMERA XE RA", 
                                 font=("Arial", 9, "bold"), bg="#0288D1", fg="white", relief="raised", pady=6,
                                 command=simulate_anpr_exit)
        btn_sim_anpr.pack(fill=tk.X, pady=(0, 6))

        # 2.4 Khung nhập tra cứu thủ công (fallback)
        f_manual = tk.LabelFrame(left_col, text=" Tra cứu thủ công (Biển số / Mã vé / Ô đỗ) ", 
                                 font=("Arial", 8, "bold"), bg="white", fg="#546E7A", padx=6, pady=4)
        f_manual.pack(fill=tk.X, pady=(4, 0))
        
        f_minput = tk.Frame(f_manual, bg="white")
        f_minput.pack(fill=tk.X, pady=2)
        ent_search = tk.Entry(f_minput, font=("Arial", 10, "bold"), width=15)
        ent_search.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))

        def on_manual_find(event=None):
            q = ent_search.get().strip()
            if not q:
                return messagebox.showwarning("Lỗi", "Vui lòng nhập biển số xe hoặc mã vé!", parent=win)
            load_vehicle_by_plate(q)

        ent_search.bind("<Return>", on_manual_find)
        btn_search = tk.Button(f_minput, text="Tìm", font=("Arial", 8, "bold"), bg="#455A64", fg="white",
                               command=on_manual_find)
        btn_search.pack(side=tk.LEFT)

        # ================= CỘT PHẢI: CHI TIẾT HÓA ĐƠN & BẢO MẬT =================
        right_col = tk.LabelFrame(container, text=" 2. HÓA ĐƠN ĐIỆN TỬ & XÁC THỰC BẢO MẬT ", 
                                  font=("Arial", 10, "bold"), bg="white", fg="#2E7D32", padx=10, pady=8)
        right_col.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        f_info = tk.Frame(right_col, bg="white")
        f_info.pack(fill=tk.X, pady=(0, 4))

        lbl_plate = tk.Label(f_info, text="- Biển số: ---", font=("Arial", 11, "bold"), bg="white", fg="#0D47A1", anchor="w")
        lbl_plate.pack(fill=tk.X, pady=1)

        lbl_ticket = tk.Label(f_info, text="- Mã vé: ---", font=("Arial", 9), bg="white", anchor="w")
        lbl_ticket.pack(fill=tk.X, pady=1)

        lbl_slot = tk.Label(f_info, text="- Vị trí đỗ: ---", font=("Arial", 9), bg="white", anchor="w")
        lbl_slot.pack(fill=tk.X, pady=1)

        lbl_vtype = tk.Label(f_info, text="- Loại xe: ---", font=("Arial", 9), bg="white", anchor="w")
        lbl_vtype.pack(fill=tk.X, pady=1)

        lbl_time = tk.Label(f_info, text="- Thời gian đỗ: ---", font=("Arial", 9), bg="white", anchor="w")
        lbl_time.pack(fill=tk.X, pady=1)

        # Khung Chứng thực Chữ ký số HMAC
        f_hmac = tk.Frame(right_col, bg="#E8F5E9", relief="ridge", bd=1, padx=6, pady=4)
        f_hmac.pack(fill=tk.X, pady=(4, 6))
        lbl_hmac = tk.Label(f_hmac, text="Chữ ký số HMAC-SHA256: [CHƯA XÁC THỰC]", 
                            font=("Consolas", 8, "bold"), bg="#E8F5E9", fg="#2E7D32", anchor="w")
        lbl_hmac.pack(fill=tk.X)

        lbl_policy = tk.Label(right_col, text="", font=("Arial", 9, "bold"), bg="white", fg="#E65100", anchor="w")
        lbl_policy.pack(fill=tk.X, pady=(0, 4))

        # Tổng tiền
        f_total = tk.Frame(right_col, bg="#FFF8E1", relief="solid", bd=1, padx=8, pady=6)
        f_total.pack(fill=tk.X, pady=(2, 6))
        tk.Label(f_total, text="TỔNG TIỀN PHẢI THU:", font=("Arial", 9, "bold"), bg="#FFF8E1", fg="#5D4037").pack(anchor="w")
        lbl_total_fee = tk.Label(f_total, text="0 VNĐ", font=("Arial", 16, "bold"), bg="#FFF8E1", fg="#C62828")
        lbl_total_fee.pack(anchor="w")
        lbl_formula = tk.Label(f_total, text="", font=("Arial", 8, "italic"), bg="#FFF8E1", fg="#795548")
        lbl_formula.pack(anchor="w")

        # Tùy chọn quy đổi ngoại tệ
        f_cur = tk.Frame(right_col, bg="white")
        f_cur.pack(fill=tk.X, pady=(0, 6))

        var_convert = tk.BooleanVar(value=False)
        f_cur_in = tk.Frame(f_cur, bg="white")

        def toggle_convert_mode():
            if var_convert.get():
                f_cur_in.pack(fill=tk.X, pady=(2, 0))
                update_conversion()
            else:
                f_cur_in.pack_forget()
                lbl_cur_result.config(text="")

        chk_convert = tk.Checkbutton(f_cur, text="Quy đổi ngoại tệ (USD, EUR, JPY...)",
                                     variable=var_convert, font=("Arial", 8, "bold"), bg="white", fg="#00796B",
                                     command=toggle_convert_mode)
        chk_convert.pack(anchor="w")

        ent_cur = tk.Entry(f_cur_in, font=("Arial", 9, "bold"), width=8, justify="center")
        ent_cur.insert(0, "USD")
        ent_cur.pack(side=tk.LEFT, padx=(0, 6))

        lbl_cur_result = tk.Label(f_cur_in, text="", font=("Arial", 9, "bold"), bg="white", fg="#1565C0")
        lbl_cur_result.pack(side=tk.LEFT)

        def update_conversion(event=None):
            preview = current_preview[0]
            if not preview or not var_convert.get():
                lbl_cur_result.config(text="")
                return
            fee_vnd = preview.get("fee_raw", 0)
            if preview.get("is_monthly"):
                lbl_cur_result.config(text="= Vé tháng miễn phí", fg="#2E7D32")
                return

            raw_cur = ent_cur.get().strip().upper()
            code = CurrencyManager.normalize_currency(raw_cur)
            rate = CurrencyManager.get_rate(code)
            if rate and rate > 0:
                converted_amt = fee_vnd / rate
                symbol = "$" if code == "USD" else ("€" if code == "EUR" else ("¥" if code in ("JPY", "CNY") else f"{code} "))
                lbl_cur_result.config(text=f"= {symbol}{converted_amt:,.2f} {code} (Tỷ giá: 1 {code} = {rate:,.0f} đ)", fg="#0D47A1")
            else:
                lbl_cur_result.config(text=f"Không tìm thấy tỷ giá '{raw_cur}'!", fg="#C62828")

        ent_cur.bind("<KeyRelease>", update_conversion)

        def show_qr_invoice_dialog():
            preview = current_preview[0]
            if not preview:
                return messagebox.showwarning("Chưa có hóa đơn", "Vui lòng chọn xe để xem hóa đơn trước khi tạo mã QR!", parent=win)

            fee = preview.get("fee_raw", 0)
            if preview.get("is_monthly") or fee <= 0:
                return messagebox.showinfo("Miễn phí", "Xe này có vé tháng hoặc phí = 0đ, không cần thanh toán!", parent=win)

            qr_win = tk.Toplevel(win)
            qr_win.title("Quét Mã VietQR Thanh Toán Online")
            qr_w, qr_h = 420, 560
            win.update_idletasks()
            wx = win.winfo_rootx()
            wy = win.winfo_rooty()
            ww = win.winfo_width()
            wh = win.winfo_height()
            qx = max(10, wx + (ww - qr_w) // 2)
            qy = max(10, wy + (wh - qr_h) // 2)
            qr_win.geometry(f"{qr_w}x{qr_h}+{qx}+{qy}")
            qr_win.resizable(False, False)
            qr_win.config(bg="#FFFFFF")
            qr_win.transient(win)
            qr_win.grab_set()

            tk.Label(qr_win, text="MÃ VIETQR THANH TOÁN ĐỘNG", font=("Arial", 13, "bold"), bg="#FFFFFF", fg="#00695C").pack(pady=(12, 2))
            tk.Label(qr_win, text="Dùng App Ngân hàng hoặc Ví điện tử quét mã:", font=("Arial", 9), bg="#FFFFFF", fg="#455A64").pack(pady=(0, 6))

            try:
                from config import BANK_ID, BANK_BIN, BANK_ACCOUNT_NO, BANK_ACCOUNT_NAME
            except Exception:
                BANK_ID, BANK_BIN, BANK_ACCOUNT_NO, BANK_ACCOUNT_NAME = "MBBank", "970422", "0987654321", "SMART PARKING CO"

            transfer_memo = f"THANHTOAN {preview['ticket_code']} {preview['license_plate']}"

            try:
                qr_img = VietQRManager.generate_vietqr_image(amount=int(fee), add_info=transfer_memo, size=240)
                if qr_img:
                    from PIL import ImageTk
                    photo = ImageTk.PhotoImage(qr_img)
                    lbl_img = tk.Label(qr_win, image=photo, bg="#FFFFFF", relief="ridge", bd=2)
                    lbl_img.image = photo
                    qr_win._qr_photo = photo
                    lbl_img.pack(pady=4)
                else:
                    tk.Label(qr_win, text="[Mã QR chưa sẵn sàng]", font=("Arial", 10, "italic"), bg="#FFFFFF", fg="#757575").pack(pady=20)
            except Exception as e_qr:
                tk.Label(qr_win, text=f"Lỗi hiển thị mã QR: {e_qr}", font=("Arial", 9, "italic"), bg="#FFFFFF", fg="red").pack(pady=10)

            # Khung thông tin tài khoản ngân hàng chi tiết
            f_bank = tk.Frame(qr_win, bg="#F5F5F5", relief="groove", bd=1, padx=12, pady=8)
            f_bank.pack(fill=tk.X, padx=25, pady=(4, 6))

            tk.Label(f_bank, text=f"Ngân hàng: {BANK_ID} (Mã BIN: {BANK_BIN})", font=("Arial", 9, "bold"), bg="#F5F5F5", fg="#00695C").pack(anchor="w")
            tk.Label(f_bank, text=f"Số tài khoản: {BANK_ACCOUNT_NO} - {BANK_ACCOUNT_NAME}", font=("Arial", 9), bg="#F5F5F5", fg="#37474F").pack(anchor="w")
            tk.Label(f_bank, text=f"Số tiền: {fee:,.0f} VNĐ", font=("Arial", 12, "bold"), bg="#F5F5F5", fg="#C62828").pack(anchor="w", pady=(3, 1))
            tk.Label(f_bank, text=f"Nội dung CK: {transfer_memo}", font=("Arial", 9, "bold"), bg="#F5F5F5", fg="#1565C0").pack(anchor="w")

            tk.Button(qr_win, text="Đóng", font=("Arial", 9, "bold"), bg="#546E7A", fg="white", width=12, command=qr_win.destroy).pack(pady=(4, 10))

        # Nút tiện ích
        btn_vietqr = tk.Button(right_col, text="TẠO MÃ VIETQR THANH TOÁN", font=("Arial", 9, "bold"), 
                               bg="#00897B", fg="white", pady=4, command=show_qr_invoice_dialog)
        btn_vietqr.pack(fill=tk.X, pady=(0, 6))

        # Nút Xác nhận thanh toán & Cho xe xuất bãi
        def do_confirm_payment():
            preview = current_preview[0]
            if not preview:
                return messagebox.showwarning("Lỗi", "Vui lòng chọn xe cần thanh toán!", parent=win)

            ans = messagebox.askyesno("Xác nhận xuất bãi", 
                                      f"Xác nhận thu {preview['fee_raw']:,.0f} VNĐ cho xe {preview['license_plate']}?\n\n"
                                      f"- Giải phóng ô đỗ {preview['slot_id']} về trạng thái Trống.\n"
                                      f"- Hoàn tất xác nhận cho xe xuất bãi.", parent=win)
            if not ans:
                return

            receipt = self.manager.check_out(preview['slot_id'])
            if receipt:
                self._sync_ui_after_sensor_change()
                
                messagebox.showinfo("Thành công", 
                                    f"Đã thu {receipt['fee_raw']:,.0f} VNĐ cho xe {receipt['license_plate']}.\n"
                                    f"Xe đã xuất bãi — ô {receipt['slot_id']} đã trở về Trống.", parent=win)
                
                # Giữ nguyên giao diện Kiosk để phục vụ các xe tiếp theo trong giờ cao điểm
                fresh_active = self.manager.get_active_vehicles()
                if fresh_active:
                    combo_cars["values"] = [c["display_text"] for c in fresh_active]
                    combo_cars.current(0)
                    load_vehicle_by_plate(fresh_active[0]["license_plate"])
                else:
                    current_preview[0] = None
                    combo_cars["values"] = ["[Bãi xe trống]"]
                    combo_cars.current(0)
                    draw_camera_idle("Bãi xe hiện đã hết xe - Đang chờ...")
                    lbl_plate.config(text="- Biển số: [BÃI XE TRỐNG]")
                    lbl_ticket.config(text="- Mã vé: ---")
                    lbl_slot.config(text="- Vị trí đỗ: ---")
                    lbl_vtype.config(text="- Loại xe: ---")
                    lbl_time.config(text="- Thời gian: ---")
                    lbl_hmac.config(text="Chữ ký số HMAC: [CHƯA XÁC THỰC]")
                    lbl_policy.config(text="")
                    lbl_total_fee.config(text="0 VNĐ", fg="#37474F")
                    lbl_formula.config(text="")

                ent_search.delete(0, tk.END)
                ent_search.focus_set()

        # Nút Đóng Trạm Thu Phí
        def on_kiosk_close():
            self._kiosk_reload_cb = None
            self._kiosk_current_query = None
            win.destroy()

        btn_close_kiosk = tk.Button(right_col, text="Đóng (Về màn hình chính)", 
                                    font=("Arial", 9), bg="#78909C", fg="white", pady=3,
                                    command=on_kiosk_close)
        btn_close_kiosk.pack(fill=tk.X, side=tk.BOTTOM, pady=(4, 0))
        win.protocol("WM_DELETE_WINDOW", on_kiosk_close)

        btn_pay = tk.Button(right_col, text="XÁC NHẬN THU PHÍ & CHO XE RA", 
                            font=("Arial", 11, "bold"), bg="#2E7D32", fg="white", pady=8, relief="raised",
                            command=do_confirm_payment)
        btn_pay.pack(fill=tk.X, side=tk.BOTTOM)

        # Hàm load dữ liệu xe theo biển số hoặc chuỗi tra cứu
        def load_vehicle_by_plate(query_str: str):
            self._kiosk_current_query = query_str
            self._kiosk_reload_cb = lambda: (load_vehicle_by_plate(self._kiosk_current_query) if getattr(self, '_kiosk_current_query', None) and win.winfo_exists() else None)
            preview = self.manager.preview_checkout(query_str)
            if not preview:
                current_preview[0] = None
                draw_camera_idle("Không tìm thấy xe trong bãi!")
                lbl_plate.config(text="- Biển số: [KHÔNG TÌM THẤY]")
                lbl_ticket.config(text="- Mã vé: ---")
                lbl_slot.config(text="- Vị trí đỗ: ---")
                lbl_vtype.config(text="- Loại xe: ---")
                lbl_time.config(text="- Thời gian: ---")
                lbl_hmac.config(text="Chữ ký số HMAC: [KHÔNG TÌM THẤY]")
                lbl_policy.config(text="")
                lbl_total_fee.config(text="0 VNĐ", fg="#C62828")
                lbl_formula.config(text="")
                return messagebox.showerror("Không tìm thấy", f"Không tìm thấy xe '{query_str}' trong bãi!", parent=win)

            current_preview[0] = preview
            draw_camera_scan(preview['license_plate'])

            lat = round(random.uniform(11.5, 15.8), 1)
            conf = round(random.uniform(98.8, 99.7), 1)
            lbl_tele_lat.config(text=f"| Độ trễ: {lat} ms")
            lbl_tele_conf.config(text=f"| Độ tin cậy AI: {conf}%")

            lbl_plate.config(text=f"- Biển số: {preview['license_plate']}")
            lbl_ticket.config(text=f"- Mã vé: {preview['ticket_code']}  |  Kích thước: {preview.get('dimensions', 'Tiêu chuẩn')}")
            cat_text = CATEGORY_DISPLAY.get(preview['category'], preview['category'])
            subz_text = SUBZONE_DISPLAY.get(preview['zone_name'], preview['zone_name'])
            lbl_slot.config(text=f"- Vị trí đỗ: {cat_text} - {subz_text} (Ô {preview['slot_id']})")
            vtype_disp = VEHICLE_TYPE_MAP.get(preview.get('vehicle_type'), preview.get('vehicle_type', 'Ô tô'))
            stype_disp = SLOT_TYPE_MAP.get(preview.get('slot_type'), preview.get('slot_type', 'Tiêu chuẩn'))
            lbl_vtype.config(text=f"- Loại xe: {vtype_disp}  |  Kiểu ô: {stype_disp}")
            lbl_time.config(text=f"- Thời gian: {preview['entry_time']} -> {preview['checkout_time']} ({preview['parked_hours']}h)")

            # Chữ ký HMAC
            sig = preview.get("hmac_signature", "VERIFIED")
            lbl_hmac.config(text=f"Chữ ký số HMAC: {sig} (Hợp lệ)")

            # Chính sách & Tổng tiền
            if preview.get("is_monthly"):
                lbl_policy.config(text=f"[Chính sách]: {preview.get('discount_reason', 'Vé tháng hợp lệ')}", fg="#2E7D32")
                lbl_total_fee.config(text="0 VNĐ (Miễn phí)", fg="#2E7D32")
                lbl_formula.config(text="Xe sử dụng Vé tháng hợp lệ còn hạn sử dụng")
            else:
                fee_val = preview.get("fee_raw", 0)
                disc_amount = preview.get("discount_amount", 0)
                if preview.get("discount_applied"):
                    lbl_policy.config(text=f"[Ưu đãi]: {preview.get('discount_reason', 'Giảm 30% vì thời tiết xấu')}", fg="#E65100")
                    lbl_formula.config(text=f"{preview.get('discount_reason', 'Giảm 30% vì thời tiết xấu')} (-{disc_amount:,.0f} VNĐ)")
                elif preview.get("slot_type") == "vip" or preview.get("vehicle_type") == "LuxuryCar":
                    lbl_policy.config(text="[Chính sách]: Xe sang / Đỗ ô VIP (Phụ thu x1.2 phí dịch vụ)", fg="#1565C0")
                    lbl_formula.config(text=f"Tổng giờ đỗ: {preview['parked_hours']}h x Đơn giá xe sang/VIP")
                else:
                    lbl_policy.config(text="")
                    lbl_formula.config(text=f"Tổng giờ đỗ: {preview['parked_hours']}h")

                lbl_total_fee.config(text=f"{fee_val:,.0f} VNĐ", fg="#C62828")

            update_conversion()

        def on_combo_select(event=None):
            selected_txt = combo_cars.get()
            if selected_txt and not selected_txt.startswith("[Bãi xe"):
                load_vehicle_by_plate(selected_txt)

        combo_cars.bind("<<ComboboxSelected>>", on_combo_select)

        # Chọn mặc định xe đầu tiên nếu bãi có xe
        if active_list:
            load_vehicle_by_plate(active_list[0]["license_plate"])
        else:
            draw_camera_idle("Bãi xe hiện đang trống - Không có xe nào!")

    def open_currency_rates(self):
        """Cửa sổ tra cứu tỷ giá ngoại tệ toàn cầu và công cụ quy đổi tiền tệ sang VNĐ"""
        win = tk.Toplevel(self.root)
        win.title("Bảng Tỷ Giá Ngoại Tệ Toàn Cầu (Exchange Rates to VND)")
        win.geometry("560x520")
        win.config(bg="#F5F5F5")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()
        win.focus_force()

        # Căn giữa cửa sổ
        w, h = 560, 520
        self.root.update_idletasks()
        rx = self.root.winfo_rootx()
        ry = self.root.winfo_rooty()
        rw = self.root.winfo_width()
        rh = self.root.winfo_height()
        x = max(10, rx + (rw - w) // 2)
        y = max(10, ry + (rh - h) // 2)
        win.geometry(f"{w}x{h}+{x}+{y}")

        tk.Label(win, text="BẢNG TỶ GIÁ NGOẠI TỆ TOÀN CẦU", font=("Arial", 13, "bold"), bg="#F5F5F5", fg="#00695C").pack(pady=(12, 2))
        lbl_sync = tk.Label(win, text=f"Cập nhật: {CurrencyManager._last_updated} (Tự động lặp lại mỗi 1 giờ / Có lưu JSON ngoại tuyến)", font=("Arial", 8, "italic"), bg="#F5F5F5", fg="#546E7A")
        lbl_sync.pack(pady=(0, 8))

        # Khung tìm kiếm nhanh mã tiền tệ
        frame_search = tk.Frame(win, bg="#F5F5F5")
        frame_search.pack(fill=tk.X, padx=20, pady=(0, 6))
        tk.Label(frame_search, text="Tìm mã ngoại tệ (USD, EUR, JPY...):", font=("Arial", 9, "bold"), bg="#F5F5F5").pack(side=tk.LEFT)
        ent_cur_search = tk.Entry(frame_search, font=("Arial", 10), width=12)
        ent_cur_search.pack(side=tk.LEFT, padx=6)

        # Bảng hiển thị tỷ giá
        frame_tree = tk.Frame(win, bg="white")
        frame_tree.pack(fill=tk.BOTH, expand=True, padx=20, pady=0)

        tree_cur = ttk.Treeview(frame_tree, columns=("code", "rate", "example"), show="headings", height=9)
        tree_cur.heading("code", text="Mã Tiền Tệ")
        tree_cur.heading("rate", text="1 Đơn Vị -> VNĐ")
        tree_cur.heading("example", text="Ví dụ phí gửi xe ($1)")
        tree_cur.column("code", width=100, anchor=tk.CENTER)
        tree_cur.column("rate", width=200, anchor=tk.E)
        tree_cur.column("example", width=180, anchor=tk.E)

        scroll = ttk.Scrollbar(frame_tree, orient="vertical", command=tree_cur.yview)
        tree_cur.configure(yscrollcommand=scroll.set)
        tree_cur.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        def populate_tree(filter_text=""):
            for it in tree_cur.get_children():
                tree_cur.delete(it)
            rates = CurrencyManager._rates_to_vnd or {}
            filter_text = filter_text.strip().upper()
            
            # Ưu tiên các loại tiền phổ biến lên đầu
            popular = ["USD", "EUR", "JPY", "GBP", "CNY", "KRW", "SGD", "THB", "AUD", "CAD"]
            all_codes = list(rates.keys())
            sorted_codes = [c for c in popular if c in rates] + [c for c in sorted(all_codes) if c not in popular]

            for code in sorted_codes:
                if not filter_text or filter_text in code:
                    val = rates[code]
                    tree_cur.insert("", "end", values=(code, f"{val:,.2f} VNĐ", f"1 {code} = {val:,.0f} đ"))

        populate_tree()

        ent_cur_search.bind("<KeyRelease>", lambda e: populate_tree(ent_cur_search.get()))

        # Khung công cụ đổi tiền nhanh (Converter)
        frame_calc = tk.LabelFrame(win, text=" Máy tính quy đổi nhanh ", font=("Arial", 9, "bold"), bg="#F5F5F5", padx=10, pady=6)
        frame_calc.pack(fill=tk.X, padx=20, pady=8)

        tk.Label(frame_calc, text="Số tiền:", bg="#F5F5F5").pack(side=tk.LEFT)
        ent_amt = tk.Entry(frame_calc, width=8, font=("Arial", 10), justify="center")
        ent_amt.insert(0, "10")
        ent_amt.pack(side=tk.LEFT, padx=4)

        combo_calc_cur = ttk.Combobox(frame_calc, values=["USD", "EUR", "JPY", "GBP", "CNY", "KRW", "SGD", "THB", "AUD"], width=6, state="readonly")
        combo_calc_cur.current(0)
        combo_calc_cur.pack(side=tk.LEFT, padx=4)

        lbl_calc_res = tk.Label(frame_calc, text="= 258,000 VNĐ", font=("Arial", 10, "bold"), fg="#1B5E20", bg="#F5F5F5")
        lbl_calc_res.pack(side=tk.LEFT, padx=10)

        def calculate_conversion(event=None):
            try:
                amt = float(ent_amt.get().strip() or 0)
                cur = combo_calc_cur.get()
                rate = CurrencyManager.get_rate(cur)
                total = amt * rate
                lbl_calc_res.config(text=f"= {total:,.0f} VNĐ")
            except:
                lbl_calc_res.config(text="= 0 VNĐ")

        ent_amt.bind("<KeyRelease>", calculate_conversion)
        combo_calc_cur.bind("<<ComboboxSelected>>", calculate_conversion)
        calculate_conversion()

        # Nút làm mới tỷ giá ngay lập tức qua API
        def refresh_api():
            btn_refresh.config(state="disabled", text="Đang tải...")
            import threading
            def run():
                success = CurrencyManager.fetch_rates()
                def done():
                    btn_refresh.config(state="normal", text="Làm mới ngay (API)")
                    lbl_sync.config(text=f"Cập nhật: {CurrencyManager._last_updated} (Tự động lặp lại mỗi 1 giờ / Có lưu JSON ngoại tuyến)")
                    populate_tree(ent_cur_search.get())
                    calculate_conversion()
                    if success:
                        messagebox.showinfo("Thành công", f"Đã quét thành công {len(CurrencyManager._rates_to_vnd)} loại tiền tệ và lưu vào exchange_rate.json!", parent=win)
                    else:
                        messagebox.showwarning("Ngoại tuyến", "Không có mạng Internet! Đã nạp lại dữ liệu tỷ giá từ bộ nhớ đệm JSON.", parent=win)
                win.after(0, done)
            threading.Thread(target=run, daemon=True).start()

        btn_box = tk.Frame(win, bg="#F5F5F5")
        btn_box.pack(fill=tk.X, padx=20, pady=(0, 10))

        btn_refresh = tk.Button(btn_box, text="Làm mới ngay (API)", bg="#00897B", fg="white", font=("Arial", 9, "bold"), command=refresh_api)
        btn_refresh.pack(side=tk.LEFT)

        tk.Button(btn_box, text="Đóng", bg="#757575", fg="white", font=("Arial", 9, "bold"), width=8, command=win.destroy).pack(side=tk.RIGHT)


    def find_lost_car(self):
        plate = self.entry_search.get().strip().upper()
        if not plate:
            return messagebox.showwarning("Lỗi", "Vui lòng nhập biển số xe cần tìm!")
        slot_id = self.manager.search_vehicle(plate)
        if slot_id:
            cat, subz = self.manager.get_slot_location(slot_id)
            self.select_category(cat)
            self.select_subzone(subz)
            cat_disp = CATEGORY_DISPLAY.get(cat, cat)
            subz_disp = SUBZONE_DISPLAY.get(subz, subz)
            messagebox.showinfo("Tìm thấy", f"Xe biển số {plate} đang đỗ tại:\n- Khu vực: {cat_disp}\n- Vị trí: {subz_disp} (Ô {slot_id})")
        else: 
            messagebox.showerror("Không thấy", f"Không tìm thấy xe {plate} trong bãi!")

    def register_monthly(self):
        """Cửa sổ Quản lý & Gia hạn Thẻ Vé Tháng (30 Ngày)"""
        win = tk.Toplevel(self.root)
        win.title("Quản Lý Thẻ Vé Tháng (30 Ngày)")
        win_w, win_h = 580, 520
        self.root.update_idletasks()
        rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
        rw, rh = self.root.winfo_width(), self.root.winfo_height()
        win.geometry(f"{win_w}x{win_h}+{max(10, rx + (rw - win_w)//2)}+{max(10, ry + (rh - win_h)//2)}")
        win.resizable(False, False)
        win.config(bg="#F4F6F7")
        win.transient(self.root)
        win.grab_set()
        win.focus_force()

        tk.Label(win, text="QUẢN LÝ & GIA HẠN THẺ VÉ THÁNG", font=("Arial", 12, "bold"), bg="#F4F6F7", fg="#1565C0").pack(pady=(12, 6))

        # Khung đăng ký mới
        f_reg = tk.LabelFrame(win, text=" Đăng Ký Vé Tháng (30 ngày) ", font=("Arial", 9, "bold"), bg="white", padx=10, pady=8)
        f_reg.pack(fill=tk.X, padx=15, pady=(0, 8))

        row1 = tk.Frame(f_reg, bg="white")
        row1.pack(fill=tk.X, pady=2)
        tk.Label(row1, text="Biển số xe:", bg="white", font=("Arial", 9, "bold"), width=12, anchor="w").pack(side=tk.LEFT)
        ent_plate = tk.Entry(row1, font=("Arial", 10, "bold"), width=15)
        ent_plate.pack(side=tk.LEFT, padx=(0, 10))
        curr_p = self.entry_plate.get().strip().upper()
        if curr_p:
            ent_plate.insert(0, curr_p)

        tk.Label(row1, text="Loại xe:", bg="white", font=("Arial", 9, "bold"), width=8, anchor="w").pack(side=tk.LEFT)
        cb_vtype = ttk.Combobox(row1, values=["Xe máy", "Ô tô con", "Ô tô lớn"], state="readonly", width=12)
        cb_vtype.current(0)
        cb_vtype.pack(side=tk.LEFT)

        row2 = tk.Frame(f_reg, bg="white")
        row2.pack(fill=tk.X, pady=2)
        tk.Label(row2, text="Chủ xe:", bg="white", font=("Arial", 9), width=12, anchor="w").pack(side=tk.LEFT)
        ent_owner = tk.Entry(row2, font=("Arial", 10), width=15)
        ent_owner.pack(side=tk.LEFT, padx=(0, 10))
        ent_owner.insert(0, "Khách hàng")

        tk.Label(row2, text="Số ĐT:", bg="white", font=("Arial", 9), width=8, anchor="w").pack(side=tk.LEFT)
        ent_phone = tk.Entry(row2, font=("Arial", 10), width=12)
        ent_phone.pack(side=tk.LEFT)
        ent_phone.insert(0, "0900000000")

        # Khung danh sách vé tháng
        f_list = tk.LabelFrame(win, text=" Danh Sách Thẻ Vé Tháng Hiện Có ", font=("Arial", 9, "bold"), bg="white", padx=10, pady=6)
        f_list.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 8))

        cols = ("plate", "type", "owner", "expiry", "days", "status")
        tree_pass = ttk.Treeview(f_list, columns=cols, show="headings", height=8)
        headers = [("plate", 95, "Biển Số"), ("type", 80, "Loại Xe"), ("owner", 100, "Chủ Xe"),
                   ("expiry", 90, "Hạn Sử Dụng"), ("days", 75, "Còn Lại"), ("status", 90, "Trạng Thái")]
        for col_id, col_w, col_text in headers:
            tree_pass.heading(col_id, text=col_text)
            tree_pass.column(col_id, width=col_w, anchor=tk.CENTER)
        tree_pass.pack(fill=tk.BOTH, expand=True)

        vtype_display_map = {
            "Motorbike": "Xe máy",
            "MiniCar": "Ô tô nhỏ",
            "StandardCar": "Ô tô con",
            "LargeCar": "Ô tô lớn",
            "LuxuryCar": "Xe sang VIP"
        }

        def refresh_table():
            for item in tree_pass.get_children():
                tree_pass.delete(item)
            for p, info in self.manager.monthly_passes.items():
                is_valid, days_left, status_msg = self.manager.check_monthly_status(p)
                status_display = "Hợp lệ" if is_valid else "Hết hạn"
                days_display = f"{days_left} ngày" if days_left >= 0 else f"Quá {-days_left} ngày"
                raw_vt = info.get("vehicle_type", "Motorbike")
                tree_pass.insert("", tk.END, values=(
                    p,
                    vtype_display_map.get(raw_vt, raw_vt),
                    info.get("owner_name", "N/A"),
                    info.get("expiry_date", "N/A"),
                    days_display,
                    status_display
                ))

        refresh_table()

        def do_add_pass():
            p = ent_plate.get().strip().upper()
            if not p:
                return messagebox.showwarning("Lỗi", "Vui lòng nhập biển số xe!", parent=win)
            if not DataValidator.check_plate(p):
                return messagebox.showerror("Lỗi định dạng", "Biển số xe không hợp lệ theo chuẩn Việt Nam!\nVí dụ: 41A-872.51 hoặc 59P1-123.45", parent=win)

            if p in self.manager.monthly_passes:
                is_valid, days_left, msg = self.manager.check_monthly_status(p)
                if is_valid:
                    ans = messagebox.askyesno("Vé đã tồn tại", f"Xe {p} hiện đã có thẻ vé tháng (Còn {days_left} ngày)!\nBạn có muốn gia hạn thêm 30 ngày không?", parent=win)
                    if ans:
                        ok, new_exp = self.manager.renew_monthly_pass(p, days=30)
                        refresh_table()
                        messagebox.showinfo("Thành công", f"Đã gia hạn thành công cho xe {p}!\nHạn mới đến: {new_exp}", parent=win)
                    return

            vt = cb_vtype.get()
            v_class = "Motorbike" if "Xe máy" in vt or "Xe may" in vt else ("LargeCar" if "lớn" in vt or "lon" in vt else "StandardCar")
            ow = ent_owner.get().strip() or "Khách hàng"
            ph = ent_phone.get().strip() or "0900000000"
            exp = self.manager.register_monthly_pass(p, vehicle_type=v_class, owner_name=ow, phone=ph, days=30)
            refresh_table()
            messagebox.showinfo("Thành công", f"Đã cấp thẻ vé tháng 30 ngày cho xe {p}!\nHạn sử dụng đến: {exp}", parent=win)

        btn_add = tk.Button(f_reg, text="+ Cấp Vé Tháng (30 ngày)", bg="#2E7D32", fg="white", font=("Arial", 9, "bold"), command=do_add_pass)
        btn_add.pack(fill=tk.X, pady=(6, 2))

        # Action buttons on selected item
        f_act = tk.Frame(win, bg="#F4F6F7")
        f_act.pack(fill=tk.X, padx=15, pady=(0, 10))

        def do_renew_pass():
            sel = tree_pass.selection()
            if not sel:
                return messagebox.showwarning("Chú ý", "Vui lòng chọn 1 thẻ xe trong danh sách để gia hạn!", parent=win)
            item_vals = tree_pass.item(sel[0], 'values')
            target_plate = item_vals[0]
            ok, new_exp = self.manager.renew_monthly_pass(target_plate, days=30)
            if ok:
                refresh_table()
                messagebox.showinfo("Thành công", f"Đã gia hạn thành công cho xe {target_plate} thêm 30 ngày!\nHạn mới đến: {new_exp}", parent=win)
            else:
                messagebox.showerror("Lỗi", new_exp, parent=win)

        def do_delete_pass():
            sel = tree_pass.selection()
            if not sel:
                return messagebox.showwarning("Chú ý", "Vui lòng chọn 1 thẻ xe trong danh sách để xóa!", parent=win)
            item_vals = tree_pass.item(sel[0], 'values')
            target_plate = item_vals[0]
            if messagebox.askyesno("Xác nhận", f"Bạn có chắc muốn hủy thẻ vé tháng của xe {target_plate}?", parent=win):
                if target_plate in self.manager.monthly_passes:
                    del self.manager.monthly_passes[target_plate]
                    self.manager.save_monthly_passes()
                    refresh_table()
                    messagebox.showinfo("Thành công", f"Đã hủy thẻ vé tháng của xe {target_plate}!", parent=win)

        btn_renew = tk.Button(f_act, text="Gia hạn (+30 ngày)", bg="#0288D1", fg="white", font=("Arial", 10, "bold"), command=do_renew_pass)
        btn_renew.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))

        btn_del = tk.Button(f_act, text="Hủy thẻ", bg="#D32F2F", fg="white", font=("Arial", 10, "bold"), command=do_delete_pass)
        btn_del.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(5, 0))

    def open_notifications(self, on_close=None):
        """Cửa sổ danh sách thông báo cấp lại mật khẩu dạng Popup thu gọn"""
        win = tk.Toplevel(self.root)
        win.title("Yêu Cầu Cấp Lại Mật Khẩu")
        win.geometry("460x360")
        win.config(bg="#f9f9f9")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()
        win.focus_force()

        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        win.geometry(f"460x360+{int((sw-460)/2)}+{int((sh-360)/2)}")

        tk.Label(win, text="YÊU CẦU CẤP LẠI MẬT KHẨU", font=("Arial", 12, "bold"), bg="#f9f9f9", fg="#333").pack(pady=(12, 4))

        frame_list = tk.Frame(win, bg="#f9f9f9")
        frame_list.pack(fill=tk.BOTH, expand=True, padx=20, pady=5)

        def refresh_ui():
            for w in frame_list.winfo_children():
                w.destroy()

            auth = AuthManager()
            reqs = auth.get_reset_requests()

            if not reqs:
                tk.Label(frame_list, text="Hiện tại không có yêu cầu nào mới!", font=("Arial", 11), bg="#f9f9f9", fg="#4CAF50").pack(pady=40)
                btn_clear_all.config(state="disabled")
                return

            btn_clear_all.config(state="normal")
            tk.Label(frame_list, text=f"Danh sách {len(reqs)} nhân viên đang chờ duyệt:", font=("Arial", 10, "italic"), bg="#f9f9f9", fg="#666").pack(anchor="w", pady=(0, 5))

            container = tk.Frame(frame_list, bg="white", relief="groove", bd=1)
            container.pack(fill=tk.BOTH, expand=True)

            for u in reqs:
                row = tk.Frame(container, bg="white", pady=6, padx=10)
                row.pack(fill=tk.X, expand=True)

                tk.Label(row, text=f"{u}", font=("Arial", 11, "bold"), bg="white", fg="#212121").pack(side=tk.LEFT)

                def do_dismiss(target_user=u):
                    auth = AuthManager()
                    auth.clear_reset_request(target_user)
                    refresh_ui()

                def do_reset_123(target_user=u):
                    auth = AuthManager()
                    auth.reset_password(target_user, "123")
                    auth.clear_reset_request(target_user)
                    messagebox.showinfo("Thành công", f"Đã đặt lại mật khẩu cho '{target_user}' về mặc định là: '123'!", parent=win)
                    refresh_ui()

                btn_x = tk.Button(row, text="X", bg="#FFCDD2", fg="#B71C1C", font=("Arial", 9, "bold"), width=3, relief="flat", cursor="hand2", command=do_dismiss)
                btn_x.pack(side=tk.RIGHT, padx=(4, 0))

                btn_123 = tk.Button(row, text="123", bg="#C8E6C9", fg="#1B5E20", font=("Arial", 9, "bold"), width=4, relief="flat", cursor="hand2", command=do_reset_123)
                btn_123.pack(side=tk.RIGHT, padx=4)

        def clear_all():
            if messagebox.askyesno("Xác nhận", "Bạn có chắc chắn muốn xóa tất cả thông báo chờ duyệt?", parent=win):
                auth = AuthManager()
                auth.clear_all_reset_requests()
                refresh_ui()

        def do_close():
            if on_close:
                on_close()
            win.destroy()

        btn_bottom = tk.Frame(win, bg="#f9f9f9")
        btn_bottom.pack(fill=tk.X, padx=20, pady=(5, 12))
        
        btn_clear_all = tk.Button(btn_bottom, text="Xóa toàn bộ", bg="#EEEEEE", fg="#D32F2F", font=("Arial", 9), command=clear_all)
        btn_clear_all.pack(side=tk.LEFT)
        
        tk.Button(btn_bottom, text="Đóng", bg="#757575", fg="white", font=("Arial", 10, "bold"), width=8, command=do_close).pack(side=tk.RIGHT)
        win.protocol("WM_DELETE_WINDOW", do_close)

        refresh_ui()

    def decrypt_audit_logs(self):
        """Xác thực mã PIN Admin trước khi mở Bảng Chốt Ca Doanh Thu (Z-Report) & Đối soát"""
        SecurityHelper.verify_admin_pin(self.root, self._do_decrypt_audit_logs)

    def _do_decrypt_audit_logs(self):
        """Mở cửa sổ Bảng chốt ca doanh thu & đối soát kiểm toán (Z-Report) theo Mẫu 1 chuẩn thực tế"""
        shift_name = self.combo_shift.get() if hasattr(self, 'combo_shift') else "Ca Sáng (06:00 - 14:00)"
        summary = self.manager.get_shift_summary(shift_name)
        curr_u = getattr(self, "current_user", "admin")

        win = tk.Toplevel(self.root)
        win.title("Bảng Tổng Kết Chốt Ca & Đối Soát Doanh Thu (Z-Report)")
        win_w, win_h = 620, 590
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        win.geometry(f"{win_w}x{win_h}+{int((sw-win_w)/2)}+{int((sh-win_h)/2)}")
        win.resizable(False, False)
        win.config(bg="#ECEFF1")
        win.transient(self.root)
        win.grab_set()
        win.focus_force()

        # 1. Header Banner
        header = tk.Frame(win, bg="#3E2723", height=50)
        header.pack(fill=tk.X)
        tk.Label(header, text="BẢNG TỔNG KẾT CHỐT CA & ĐỐI SOÁT DOANH THU (Z-REPORT)",
                 font=("Arial", 11, "bold"), fg="#FFF8E1", bg="#3E2723").pack(pady=(6, 1))
        tk.Label(header, text="Kiểm toán tự động - Xác thực chữ ký số & Mã hóa AES",
                 font=("Arial", 8, "italic"), fg="#D7CCC8", bg="#3E2723").pack(pady=(0, 6))

        content = tk.Frame(win, bg="#ECEFF1", padx=12, pady=8)
        content.pack(fill=tk.BOTH, expand=True)

        # Thông tin ca trực
        f_info = tk.LabelFrame(content, text=" THÔNG TIN CA TRỰC ", font=("Arial", 9, "bold"), bg="white", fg="#3E2723", padx=10, pady=6)
        f_info.pack(fill=tk.X, pady=(0, 6))
        
        row1 = tk.Frame(f_info, bg="white")
        row1.pack(fill=tk.X, pady=1)
        tk.Label(row1, text=f"• Ca làm việc: {shift_name}", font=("Arial", 9, "bold"), bg="white", fg="#1565C0").pack(side=tk.LEFT)
        tk.Label(row1, text=f"Thời gian: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", font=("Arial", 9), bg="white", fg="#546E7A").pack(side=tk.RIGHT)

        row2 = tk.Frame(f_info, bg="white")
        row2.pack(fill=tk.X, pady=1)
        role_disp = "Quản trị viên (Admin)" if self.user_role == "Admin" else "Nhân viên trực ca (Staff)"
        tk.Label(row2, text=f"• Người chốt ca: {curr_u} ({role_disp})", font=("Arial", 9), bg="white", fg="#37474F").pack(side=tk.LEFT)

        # 1. Thống kê lượng xe
        f_traffic = tk.LabelFrame(content, text=" 1. THỐNG KÊ LƯU LƯỢNG XE TRONG CA ", font=("Arial", 9, "bold"), bg="white", fg="#0D47A1", padx=10, pady=6)
        f_traffic.pack(fill=tk.X, pady=(0, 6))

        tk.Label(f_traffic, text=f"• Tổng số lượt xe xuất bãi: {summary['total_exited']} lượt xe", font=("Arial", 9, "bold"), bg="white", fg="#2E7D32").pack(anchor="w")
        tk.Label(f_traffic, text=f"   - Xe máy (Vé lượt): {summary['bike_count']} lượt ({summary['bike_rev']:,.0f} VNĐ)", font=("Arial", 9), bg="white", fg="#37474F").pack(anchor="w")
        tk.Label(f_traffic, text=f"   - Ô tô con / Tiêu chuẩn: {summary['car_count']} lượt ({summary['car_rev']:,.0f} VNĐ)", font=("Arial", 9), bg="white", fg="#37474F").pack(anchor="w")
        tk.Label(f_traffic, text=f"   - Xe sang VIP (x1.2): {summary['vip_count']} lượt ({summary['vip_rev']:,.0f} VNĐ)", font=("Arial", 9), bg="white", fg="#37474F").pack(anchor="w")
        tk.Label(f_traffic, text=f"   - Xe sử dụng Vé tháng: {summary['monthly_count']} lượt (0 VNĐ - Miễn phí)", font=("Arial", 9), bg="white", fg="#546E7A").pack(anchor="w")
        tk.Label(f_traffic, text=f"• Số lượng xe đang còn tồn bãi: {summary['parked_count']} xe (Chưa thanh toán)", font=("Arial", 9, "bold"), bg="white", fg="#E65100").pack(anchor="w", pady=(2, 0))

        # 2. Tổng kết tài chính thực thu
        f_fin = tk.LabelFrame(content, text=" 2. TỔNG KẾT TÀI CHÍNH THỰC THU ", font=("Arial", 9, "bold"), bg="white", fg="#2E7D32", padx=10, pady=6)
        f_fin.pack(fill=tk.X, pady=(0, 6))

        tot_rev = summary['total_revenue']
        tk.Label(f_fin, text="TỔNG DOANH THU CA:", font=("Arial", 10, "bold"), bg="white", fg="#37474F").pack(anchor="w")
        tk.Label(f_fin, text=f"{tot_rev:,.0f} VNĐ", font=("Arial", 16, "bold"), bg="white", fg="#C62828").pack(anchor="w", pady=(1, 2))

        # 3. Trạng thái kiểm toán AES
        f_sec = tk.LabelFrame(content, text=" 3. KIỂM TOÁN BẢO MẬT (MÃ HÓA AES) ", font=("Arial", 9, "bold"), bg="white", fg="#C2185B", padx=10, pady=6)
        f_sec.pack(fill=tk.X, pady=(0, 6))

        if not summary['is_tampered']:
            tk.Label(f_sec, text="GIAO DỊCH TOÀN VẸN: Khớp 100% với dữ liệu mã hóa AES.", font=("Arial", 9, "bold"), bg="white", fg="#2E7D32").pack(anchor="w")
            tk.Label(f_sec, text="Dữ liệu đối chiếu khớp hoàn toàn, không phát hiện chỉnh sửa.", font=("Arial", 8), bg="white", fg="#546E7A").pack(anchor="w")
        else:
            tk.Label(f_sec, text=f"BÁO ĐỘNG ĐỎ: PHÁT HIỆN {len(summary['tampered_logs'])} GIAO DỊCH BỊ CAN THIỆP TRÁI PHÉP!", font=("Arial", 9, "bold"), bg="white", fg="#C62828").pack(anchor="w")
            for t_log in summary['tampered_logs'][:3]:
                tk.Label(f_sec, text=f"• {t_log}", font=("Arial", 8), bg="white", fg="#C62828").pack(anchor="w")

        # Nút bấm hành động
        f_act = tk.Frame(win, bg="#ECEFF1", padx=12, pady=8)
        f_act.pack(fill=tk.X, side=tk.BOTTOM)

        def do_export_from_zreport():
            win.destroy()
            self.root.after(100, self.export_csv)

        def do_verify_from_zreport():
            win.destroy()
            self.root.after(100, self.verify_csv_report)

        tk.Button(f_act, text="Xuất Báo Cáo CSV (Có chữ ký)", font=("Arial", 9, "bold"), bg="#607D8B", fg="white", pady=4, command=do_export_from_zreport).pack(side=tk.LEFT, padx=(0, 6))
        if self.user_role == "Admin":
            tk.Button(f_act, text="Đối Soát File CSV", font=("Arial", 9, "bold"), bg="#00897B", fg="white", pady=4, command=do_verify_from_zreport).pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(f_act, text="Lịch Sử Báo Cáo", font=("Arial", 9, "bold"), bg="#37474F", fg="white", pady=4, command=lambda: [win.destroy(), self.open_shift_reports_history()]).pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(f_act, text="Đóng", font=("Arial", 9, "bold"), bg="#757575", fg="white", width=8, pady=4, command=win.destroy).pack(side=tk.RIGHT)

    def export_csv(self):
        """Xuất Báo Cáo Ca Trực có đính kèm Mã Báo Cáo duy nhất và Chữ Ký Số HMAC-SHA256"""
        try:
            shift_name = self.combo_shift.get() if hasattr(self, 'combo_shift') else "Ca Sáng"
            today_date = datetime.now().strftime('%Y%m%d')
            clean_shift = "CaSang" if "Sáng" in shift_name else ("CaChieu" if "Chiều" in shift_name else "CaDem")
            default_name = f"BaoCao_{clean_shift}_{today_date}.csv"
            
            file_path = filedialog.asksaveasfilename(
                parent=self.root,
                defaultextension=".csv",
                filetypes=[("CSV files (*.csv)", "*.csv"), ("All files (*.*)", "*.*")],
                initialfile=default_name,
                title="Lưu Báo Cáo Ca Trực (Đính kèm Chữ Ký Số HMAC)"
            )
            if not file_path:
                return

            staff = getattr(self, "current_user", "admin")
            res = self.manager.export_shift_report(file_path, shift_name, staff_name=staff)
            self.update_report_bell()

            open_now = messagebox.askyesno(
                "Xuất Báo Cáo Thành Công",
                f"XUẤT BÁO CÁO CA TRỰC THÀNH CÔNG!\n"
                f"----------------------------------------\n"
                f"• Mã Báo Cáo: {res['report_code']}\n"
                f"• Người lập: {staff}\n"
                f"• Ca trực: {shift_name}\n"
                f"• Tổng doanh thu: {res['total_revenue']:,.0f} VNĐ ({res['record_count']} lượt xe)\n"
                f"• File lưu tại: {os.path.basename(file_path)}\n"
                f"• Chữ ký số HMAC: {res['signature'][:16]}...\n\n"
                f"Đã đóng dấu chữ ký số HMAC-SHA256 vào cuối file CSV và lưu nhật ký kiểm toán.\n\n"
                f"Bạn có muốn MỞ FILE CSV này để xem ngay trên Excel không?",
                parent=self.root
            )
            if open_now:
                try:
                    os.startfile(file_path)
                except Exception:
                    pass
        except PermissionError:
            messagebox.showerror(
                "Lỗi Ghi File",
                f"Không thể ghi đè file báo cáo!\n\n"
                "Nguyên nhân: File này đang được mở bởi Microsoft Excel hoặc một chương trình khác.\n"
                "Vui lòng đóng file Excel lại hoặc chọn tên file khác rồi xuất lại!",
                parent=self.root
            )
        except Exception as e:
            messagebox.showerror("Lỗi Xuất Báo Cáo", f"Đã xảy ra lỗi khi xuất file báo cáo:\n{e}", parent=self.root)

    def verify_csv_report(self, file_path=None):
        """Đối soát và kiểm tra tính toàn vẹn của file CSV do nhân viên nộp qua mạng"""
        if not file_path or not os.path.exists(file_path):
            file_path = filedialog.askopenfilename(
                title="Chọn file CSV báo cáo để đối soát tính toàn vẹn",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
            )
        if not file_path:
            return

        res = self.manager.verify_csv_report(file_path)

        if not res.get("valid"):
            err_msg = res.get("error", "")
            if not err_msg and not res.get("hmac_matches"):
                err_msg = "Chữ ký số HMAC-SHA256 KHÔNG KHỚP! File đã bị chỉnh sửa nội dung trái phép sau khi xuất."

            details = ""
            if res.get("tampered_rows"):
                details = "\n\nCÁC DÒNG BỊ PHÁT HIỆN SỬA ĐỔI SỐ TIỀN:\n"
                for row in res["tampered_rows"]:
                    details += f"• Xe {row['license_plate']} ({row['ticket_code']}):\n"
                    details += f"   - Trong file CSV ghi: {row['csv_fee']:,.0f} VNĐ\n"
                    details += f"   - Hệ thống máy chủ ghi: {row['db_fee']:,.0f} VNĐ\n"
                    details += f"   - Chênh lệch gian lận: {row['diff']:,.0f} VNĐ\n"

            msg = (
                f"BÁO ĐỘNG ĐỎ - PHÁT HIỆN GIAN LẬN SỬA FILE CSV!\n"
                f"========================================\n"
                f"• File kiểm tra: {os.path.basename(file_path)}\n"
                f"• Mã Báo Cáo ghi trên file: {res.get('report_code', 'Không xác định')}\n"
                f"• Người lập ghi trên file: {res.get('staff_name', 'Không xác định')}\n"
                f"• Chữ ký số HMAC: KHÔNG HỢP LỆ (Bị sai lệch)\n"
                f"• Nguyên nhân: {err_msg}"
                f"{details}\n"
                f"HỆ THỐNG TỪ CHỐI DUYỆT BÁO CÁO NÀY!"
            )
            messagebox.showerror("BÁO ĐỘNG GIAN LẬN FILE CSV", msg, parent=self.root)
        else:
            audit_note = "ĐÃ TÌM THẤY LỊCH SỬ BÀN GIAO TRÊN MÁY CHỦ" if res.get("audit_found") else "Khớp chữ ký hệ thống"
            msg = (
                f"BÁO CÁO HỢP LỆ & TOÀN VẸN 100%!\n"
                f"========================================\n"
                f"• File kiểm tra: {os.path.basename(file_path)}\n"
                f"• Mã Báo Cáo: {res['report_code']}\n"
                f"• Nhân viên lập: {res['staff_name']}\n"
                f"• Ca trực: {res['shift_name']}\n"
                f"• Tổng doanh thu xác thực: {res['csv_total_revenue']:,.0f} VNĐ ({res['csv_record_count']} xe)\n"
                f"• Chữ ký số HMAC-SHA256: HỢP LỆ (Trùng khớp 100%)\n"
                f"• Nhật ký Audit Log: {audit_note}\n\n"
                f"Không có bất kỳ dấu hiệu sửa đổi nào. Báo cáo hoàn toàn trung thực!"
            )
            messagebox.showinfo("Xác Thực Báo Cáo Thành Công", msg, parent=self.root)

    def update_report_bell(self):
        """Cập nhật số thông báo trên nút báo cáo CSV"""
        if not getattr(self, '_is_active', True):
            return
        if not hasattr(self, 'btn_report_bell') or not self.btn_report_bell.winfo_exists():
            return
        try:
            unread = self.manager.get_unread_reports_count()
            active_total = self.manager.get_active_reports_count()
            if unread > 0:
                self.btn_report_bell.config(
                    text=f"Báo cáo ({unread} mới)",
                    bg="#FF6F00",
                    fg="white",
                    font=("Arial", 9, "bold")
                )
            else:
                self.btn_report_bell.config(
                    text=f"Báo cáo ({active_total})",
                    bg="#37474F",
                    fg="#ECEFF1",
                    font=("Arial", 9)
                )
        except Exception:
            pass
        if getattr(self, '_is_active', True):
            try:
                self.root.after(8000, self.update_report_bell)
            except Exception:
                pass

    def open_shift_reports_history(self):
        """Hiển thị cửa sổ Lịch Sử Báo Cáo & Chốt Ca (CSV Audit Trail) với tính năng Lưu Trữ & Xóa"""
        win = tk.Toplevel(self.root)
        win.title("Lịch Sử Báo Cáo Doanh Thu & Bàn Giao Ca (CSV)")
        win_w, win_h = 980, 620
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        win.geometry(f"{win_w}x{win_h}+{int((sw-win_w)/2)}+{int((sh-win_h)/2)}")
        win.minsize(860, 500)
        win.config(bg="#ECEFF1")
        win.transient(self.root)
        win.grab_set()
        win.focus_force()

        current_filter = tk.StringVar(value="active")  # 'active', 'archived', 'all'

        # Banner Header
        header = tk.Frame(win, bg="#1A3038", height=50)
        header.pack(fill=tk.X)
        tk.Label(header, text="NHẬT KÝ BÁO CÁO DOANH THU & BÀN GIAO CA (CSV)",
                 font=("Arial", 11, "bold"), fg="#80CBC4", bg="#1A3038").pack(pady=(6, 1))
        tk.Label(header, text="Quản lý báo cáo CSV đã xuất, đối soát HMAC và lưu trữ",
                 font=("Arial", 8, "italic"), fg="#B0BEC5", bg="#1A3038").pack(pady=(0, 6))

        content = tk.Frame(win, bg="#ECEFF1", padx=12, pady=6)
        content.pack(fill=tk.BOTH, expand=True)

        # 1. Thống kê nhanh
        f_stats = tk.Frame(content, bg="white", relief="ridge", bd=1, padx=10, pady=6)
        f_stats.pack(fill=tk.X, pady=(0, 6))
        
        lbl_stats_active = tk.Label(f_stats, text="• Đang hoạt động: 0", font=("Arial", 9, "bold"), bg="white", fg="#2E7D32")
        lbl_stats_active.pack(side=tk.LEFT, padx=(0, 15))

        lbl_stats_unread = tk.Label(f_stats, text="• Chưa đọc: 0", font=("Arial", 9, "bold"), bg="white", fg="#E65100")
        lbl_stats_unread.pack(side=tk.LEFT, padx=(0, 15))

        lbl_stats_archived = tk.Label(f_stats, text="• Trong kho lưu trữ: 0", font=("Arial", 9, "bold"), bg="white", fg="#795548")
        lbl_stats_archived.pack(side=tk.LEFT, padx=(0, 15))

        lbl_stats_rev = tk.Label(f_stats, text="• Doanh thu hiển thị: 0 VNĐ", font=("Arial", 9, "bold"), bg="white", fg="#1565C0")
        lbl_stats_rev.pack(side=tk.RIGHT)

        # 2. Thanh Phân Loại / Chuyển Tab View
        f_tabs = tk.Frame(content, bg="#ECEFF1")
        f_tabs.pack(fill=tk.X, pady=(0, 6))

        tk.Label(f_tabs, text="Chế độ xem:", font=("Arial", 9, "bold"), bg="#ECEFF1", fg="#37474F").pack(side=tk.LEFT, padx=(0, 8))

        btn_tab_active = tk.Button(f_tabs, font=("Arial", 9, "bold"), padx=10, pady=3, cursor="hand2", relief="raised")
        btn_tab_active.pack(side=tk.LEFT, padx=(0, 4))

        btn_tab_archived = tk.Button(f_tabs, font=("Arial", 9, "bold"), padx=10, pady=3, cursor="hand2", relief="raised")
        btn_tab_archived.pack(side=tk.LEFT, padx=(0, 4))

        btn_tab_all = tk.Button(f_tabs, font=("Arial", 9, "bold"), padx=10, pady=3, cursor="hand2", relief="raised")
        btn_tab_all.pack(side=tk.LEFT, padx=(0, 4))

        # 3. Bảng Treeview
        f_table = tk.Frame(content, bg="white")
        f_table.pack(fill=tk.BOTH, expand=True)

        cols = ("Time", "Code", "Staff", "Shift", "Revenue", "Vehicles", "Security", "Status")
        tree = ttk.Treeview(f_table, columns=cols, show="headings", selectmode="browse")
        
        tree.heading("Time", text="Thời Gian Xuất")
        tree.heading("Code", text="Mã Báo Cáo")
        tree.heading("Staff", text="Người Lập")
        tree.heading("Shift", text="Ca Trực")
        tree.heading("Revenue", text="Doanh Thu (VNĐ)")
        tree.heading("Vehicles", text="Số Lượt Xe")
        tree.heading("Security", text="Chữ Ký Số HMAC")
        tree.heading("Status", text="Trạng Thái")

        tree.column("Time", width=130, anchor="center")
        tree.column("Code", width=180, anchor="center")
        tree.column("Staff", width=85, anchor="center")
        tree.column("Shift", width=120, anchor="center")
        tree.column("Revenue", width=110, anchor="e")
        tree.column("Vehicles", width=70, anchor="center")
        tree.column("Security", width=120, anchor="center")
        tree.column("Status", width=105, anchor="center")

        tree.tag_configure("unread", background="#FFF9C4", font=("Arial", 9, "bold"))
        tree.tag_configure("read", background="white", font=("Arial", 9))
        tree.tag_configure("archived", background="#EEEEEE", foreground="#757575", font=("Arial", 9))

        scroll_y = ttk.Scrollbar(f_table, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scroll_y.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)

        def update_stats_and_tabs():
            all_r = self.manager.load_shift_reports("all")
            active_r = self.manager.load_shift_reports("active")
            archived_r = self.manager.load_shift_reports("archived")
            unread_c = self.manager.get_unread_reports_count()

            lbl_stats_active.config(text=f"• Đang hoạt động: {len(active_r)} bản")
            lbl_stats_unread.config(text=f"• Chưa đọc: {unread_c}", fg="#E65100" if unread_c > 0 else "#388E3C")
            lbl_stats_archived.config(text=f"• Trong kho lưu trữ: {len(archived_r)} bản")

            f_mode = current_filter.get()
            btn_tab_active.config(
                text=f"Hộp Thư Đến ({len(active_r)})",
                bg="#00897B" if f_mode == "active" else "#CFD8DC",
                fg="white" if f_mode == "active" else "#263238"
            )
            btn_tab_archived.config(
                text=f"Kho Lưu Trữ ({len(archived_r)})",
                bg="#795548" if f_mode == "archived" else "#CFD8DC",
                fg="white" if f_mode == "archived" else "#263238"
            )
            btn_tab_all.config(
                text=f"Tất Cả ({len(all_r)})",
                bg="#37474F" if f_mode == "all" else "#CFD8DC",
                fg="white" if f_mode == "all" else "#263238"
            )

            if f_mode == "archived":
                btn_archive_toggle.config(text="Khôi Phục Về Hiện Tại", bg="#00897B")
            else:
                btn_archive_toggle.config(text="Lưu Trữ Dòng Chọn", bg="#795548")

        def populate_tree():
            for itm in tree.get_children():
                tree.delete(itm)
            
            f_mode = current_filter.get()
            shown_reports = self.manager.load_shift_reports(f_mode)
            tot_rev = 0
            for r in shown_reports:
                t_rev = float(r.get("total_revenue", 0))
                tot_rev += t_rev
                is_archived = r.get("is_archived", False)
                is_read = r.get("is_read", False)

                if is_archived:
                    tag = "archived"
                    status_lbl = "Đã lưu kho"
                elif not is_read:
                    tag = "unread"
                    status_lbl = "Mới (Chưa đọc)"
                else:
                    tag = "read"
                    status_lbl = "Đã đọc"

                tree.insert("", "end", iid=r.get("report_code"), values=(
                    r.get("export_time", "N/A"),
                    r.get("report_code", "N/A"),
                    r.get("staff_name", "N/A"),
                    r.get("shift_name", "N/A"),
                    f"{t_rev:,.0f} đ",
                    f"{r.get('record_count', 0)} xe",
                    "HMAC Hợp Lệ" if r.get("signature") else "Chưa ký",
                    status_lbl
                ), tags=(tag,))
            
            lbl_stats_rev.config(text=f"• Doanh thu hiển thị: {tot_rev:,.0f} VNĐ")
            update_stats_and_tabs()

        def set_filter(mode: str):
            current_filter.set(mode)
            populate_tree()

        btn_tab_active.config(command=lambda: set_filter("active"))
        btn_tab_archived.config(command=lambda: set_filter("archived"))
        btn_tab_all.config(command=lambda: set_filter("all"))

        # Frame Nút Thao Tác (2 Hàng chức năng rõ ràng)
        f_actions = tk.Frame(win, bg="#ECEFF1", padx=12, pady=8)
        f_actions.pack(fill=tk.X, side=tk.BOTTOM)

        row_act_1 = tk.Frame(f_actions, bg="#ECEFF1")
        row_act_1.pack(fill=tk.X, pady=(0, 6))

        row_act_2 = tk.Frame(f_actions, bg="#ECEFF1")
        row_act_2.pack(fill=tk.X)

        def get_selected_report():
            sel = tree.selection()
            if not sel:
                messagebox.showwarning("Chưa chọn báo cáo", "Vui lòng chọn một dòng báo cáo trong bảng!", parent=win)
                return None
            code = sel[0]
            curr_reports = self.manager.load_shift_reports("all")
            for r in curr_reports:
                if r.get("report_code") == code:
                    return r
            return None

        def do_verify_selected():
            r = get_selected_report()
            if not r: return
            fpath = r.get("file_path", "")
            if fpath and os.path.exists(fpath):
                self.verify_csv_report(fpath)
            else:
                messagebox.showinfo("Chọn vị trí file", f"File tại đường dẫn gốc đã bị di chuyển hoặc đổi tên:\n{fpath}\n\nVui lòng duyệt chọn file CSV tương ứng trên máy tính.", parent=win)
                self.verify_csv_report()

        def do_open_file():
            r = get_selected_report()
            if not r: return
            fpath = r.get("file_path", "")
            if fpath and os.path.exists(fpath):
                try:
                    os.startfile(fpath)
                except Exception as e:
                    messagebox.showerror("Lỗi mở file", f"Không thể mở file: {e}", parent=win)
            else:
                messagebox.showwarning("File không tồn tại", f"Không tìm thấy file tại đường dẫn:\n{fpath}", parent=win)

        def do_mark_read():
            self.manager.mark_reports_as_read()
            self.update_report_bell()
            populate_tree()

        def do_archive_toggle():
            r = get_selected_report()
            if not r: return
            code = r.get("report_code")
            if r.get("is_archived", False):
                self.manager.unarchive_report(code)
                messagebox.showinfo("Đã Khôi Phục", f"Đã khôi phục báo cáo [{code}] về Hộp Thư Đến!", parent=win)
            else:
                self.manager.archive_report(code)
                messagebox.showinfo("Đã Lưu Trữ", f"Đã chuyển báo cáo [{code}] vào Kho Lưu Trữ!", parent=win)
            self.update_report_bell()
            populate_tree()

        def do_archive_all_read():
            count = self.manager.archive_all_read_reports()
            if count > 0:
                self.update_report_bell()
                populate_tree()
                messagebox.showinfo("Lưu Trữ Thành Công", f"Đã chuyển {count} báo cáo đã đọc vào Kho Lưu Trữ.", parent=win)
            else:
                messagebox.showinfo("Thông Báo", "Không có báo cáo đã đọc nào cần lưu trữ.", parent=win)

        def do_delete_selected():
            r = get_selected_report()
            if not r: return
            code = r.get("report_code")
            if messagebox.askyesno("Xác Nhận Xóa", f"Xóa thông báo báo cáo [{code}] khỏi danh sách?\n(File CSV trên máy vẫn được giữ nguyên)", parent=win):
                self.manager.delete_report(code)
                self.update_report_bell()
                populate_tree()
                messagebox.showinfo("Đã Xóa", f"Đã xóa báo cáo [{code}].", parent=win)

        def do_delete_all_read():
            all_r = self.manager.load_shift_reports("all")
            read_count = sum(1 for r in all_r if r.get("is_read", False))
            if read_count == 0:
                messagebox.showinfo("Thông Báo", "Không có báo cáo đã đọc nào để xóa.", parent=win)
                return

            if messagebox.askyesno("Xác Nhận Xóa Hết Đã Đọc", f"Xóa vĩnh viễn {read_count} thông báo đã đọc?\n\nFile CSV gốc vẫn giữ nguyên; nên dùng 'Lưu Trữ' nếu muốn xem lại sau.", parent=win):
                deleted = self.manager.delete_all_read_reports()
                self.update_report_bell()
                populate_tree()
                messagebox.showinfo("Đã Dọn Dẹp", f"Đã xóa vĩnh viễn {deleted} thông báo báo cáo đã đọc.", parent=win)

        def on_close():
            self.manager.mark_reports_as_read()
            self.update_report_bell()
            win.destroy()

        win.protocol("WM_DELETE_WINDOW", on_close)

        # Nút hàng 1: Nghiệp vụ
        tk.Button(row_act_1, text="Đối Soát Báo Cáo Này", font=("Arial", 9, "bold"), bg="#00897B", fg="white", pady=3, padx=8, command=do_verify_selected).pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(row_act_1, text="Mở File CSV", font=("Arial", 9, "bold"), bg="#1976D2", fg="white", pady=3, padx=8, command=do_open_file).pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(row_act_1, text="Đánh Dấu Đã Đọc Hết", font=("Arial", 9), bg="#546E7A", fg="white", pady=3, padx=8, command=do_mark_read).pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(row_act_1, text="Làm Mới", font=("Arial", 9), bg="#78909C", fg="white", pady=3, padx=8, command=populate_tree).pack(side=tk.LEFT)

        # Nút hàng 2: Lưu trữ & Xóa chống tràn
        btn_archive_toggle = tk.Button(row_act_2, text="Lưu Trữ Dòng Chọn", font=("Arial", 9, "bold"), bg="#795548", fg="white", pady=3, padx=8, command=do_archive_toggle)
        btn_archive_toggle.pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(row_act_2, text="Lưu Trữ Hết Đã Đọc", font=("Arial", 9, "bold"), bg="#E65100", fg="white", pady=3, padx=8, command=do_archive_all_read).pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(row_act_2, text="Xóa Dòng Chọn", font=("Arial", 9), bg="#D32F2F", fg="white", pady=3, padx=8, command=do_delete_selected).pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(row_act_2, text="Xóa Tất Cả Đã Đọc", font=("Arial", 9), bg="#C62828", fg="white", pady=3, padx=8, command=do_delete_all_read).pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(row_act_2, text="Đóng", font=("Arial", 9, "bold"), bg="#757575", fg="white", width=8, pady=3, command=on_close).pack(side=tk.RIGHT)

        populate_tree()

    def manage_users(self):
        """Giao diện Quản lý Tài khoản: Thêm, Sửa (tước/thăng quyền), Xóa, Đổi mật khẩu với phân cấp Admin Tổng"""
        auth = AuthManager()
        curr_u = getattr(self, "current_user", "admin")
        curr_is_super = AuthManager.is_super_admin(curr_u)

        win = tk.Toplevel(self.root)
        win.title("Quản lý Tài khoản & Phân quyền")
        win.resizable(False, False)
        win.config(bg="#f4f4f4")
        
        win.transient(self.root)
        win.grab_set()
        win.focus_force()

        win_w, win_h = 490, 285
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        win.geometry(f"{win_w}x{win_h}+{int((sw-win_w)/2)}+{int((sh-win_h)/2)}")
        
        # Header chứa Tiêu đề và Nút Chuông thông báo
        frame_hdr = tk.Frame(win, bg="#f4f4f4")
        frame_hdr.pack(fill=tk.X, padx=15, pady=(10, 2))

        tk.Label(frame_hdr, text="DANH SÁCH TÀI KHOẢN HỆ THỐNG", font=("Arial", 11, "bold"), bg="#f4f4f4", fg="#333").pack(side=tk.LEFT)

        btn_bell_user = tk.Button(frame_hdr, text="(0)", font=("Arial", 9, "bold"), relief="groove", cursor="hand2")
        btn_bell_user.pack(side=tk.RIGHT)

        # Dòng trạng thái tài khoản đang đăng nhập
        sub_title = f"Đang thao tác: {curr_u} ({'Admin Tổng (Toàn quyền)' if curr_is_super else 'Admin Thường'})"
        tk.Label(win, text=sub_title, font=("Arial", 9, "italic"), bg="#f4f4f4", fg="#00695C").pack(anchor="w", padx=15, pady=(0, 4))

        listbox = tk.Listbox(win, width=54, height=6, font=("Arial", 11))
        listbox.pack(padx=15, pady=0)

        def update_bell_status():
            reqs = auth.get_reset_requests()
            if reqs:
                btn_bell_user.config(text=f"({len(reqs)})", bg="#FF5722", fg="white")
            else:
                btn_bell_user.config(text="(0)", bg="#E0E0E0", fg="#666666")

        def open_requests():
            self.open_notifications(on_close=lambda: [load_users(), update_bell_status()])

        btn_bell_user.config(command=open_requests)

        def load_users():
            listbox.delete(0, tk.END)
            users = auth.get_all_users()
            for u, data in users.items():
                role = data.get("role", "Staff")
                if AuthManager.is_super_admin(u):
                    display_role = "Admin Tổng (Super Admin) "
                else:
                    display_role = role
                listbox.insert(tk.END, f"{u} - {display_role}")
            update_bell_status()

        load_users()

        def add_user():
            u = simpledialog.askstring("Thêm tài khoản", "Tên tài khoản mới:", parent=win)
            if not u: return
            p = simpledialog.askstring("Thêm tài khoản", "Mật khẩu:", parent=win)
            if not p: return

            # Kiểm tra quyền: Chỉ Admin Tổng mới có thể tạo thêm tài khoản Admin
            if curr_is_super:
                is_admin = messagebox.askyesno("Phân quyền", f"Bạn có muốn cấp quyền Quản trị viên (Admin) cho tài khoản '{u}' không?\n(Chọn No để tạo tài khoản Staff thông thường)", parent=win)
                target_role = "Admin" if is_admin else "Staff"
            else:
                target_role = "Staff"

            def proceed_add():
                if auth.add_user(u, p, role=target_role):
                    load_users()
                    messagebox.showinfo("Thành công", f"Đã thêm tài khoản '{u}' với vai trò '{target_role}'!", parent=win)
                else:
                    messagebox.showerror("Lỗi", "Tài khoản đã tồn tại hoặc không hợp lệ!", parent=win)

            if target_role == "Admin":
                SecurityHelper.verify_admin_pin(win, proceed_add)
            else:
                proceed_add()

        def edit_user():
            sel = listbox.curselection()
            if not sel:
                messagebox.showwarning("Chưa chọn", "Vui lòng chọn một tài khoản từ danh sách để chỉnh sửa!", parent=win)
                return

            item_text = listbox.get(sel[0])
            target_u = item_text.split(" - ")[0].strip()
            users = auth.get_all_users()
            if target_u not in users:
                messagebox.showerror("Lỗi", "Tài khoản không tồn tại trên hệ thống!", parent=win)
                return

            target_data = users[target_u]
            target_role = target_data.get("role", "Staff")
            target_is_super = AuthManager.is_super_admin(target_u)

            # 1. BẢO VỆ ADMIN TỔNG: Admin thường không thể sửa Admin Tổng
            if target_is_super and not curr_is_super:
                messagebox.showerror("Bị từ chối", f"Bạn là Admin thường, KHÔNG CÓ QUYỀN chỉnh sửa tài khoản Admin Tổng ('{target_u}')!", parent=win)
                return

            # 2. BẢO VỆ ADMIN KHÁC: Admin thường không thể tước quyền hay sửa Admin khác
            if target_role == "Admin" and not curr_is_super and curr_u != target_u:
                messagebox.showerror("Bị từ chối", f"Bạn là Admin thường, không có quyền chỉnh sửa hoặc tước quyền của Quản trị viên khác ('{target_u}')!\nChỉ Admin Tổng mới có quyền tước quyền các Admin khác.", parent=win)
                return

            # Mở cửa sổ chỉnh sửa
            w_edit = tk.Toplevel(win)
            w_edit.title(f"Chỉnh sửa: {target_u}")
            ew_w, ew_h = 390, 280
            w_edit.geometry(f"{ew_w}x{ew_h}+{int((sw-ew_w)/2)}+{int((sh-ew_h)/2)}")
            w_edit.resizable(False, False)
            w_edit.config(bg="#FAFAFA")
            w_edit.transient(win)
            w_edit.grab_set()
            w_edit.focus_force()

            tk.Label(w_edit, text=f"CHỈNH SỬA TÀI KHOẢN: {target_u}", font=("Arial", 11, "bold"), bg="#FAFAFA", fg="#0D47A1").pack(pady=(12, 4))
            cur_title = "Admin Tổng (Super Admin) " if target_is_super else target_role
            tk.Label(w_edit, text=f"Vai trò hiện tại: {cur_title}", font=("Arial", 10, "italic"), bg="#FAFAFA", fg="#555").pack(pady=(0, 8))

            frame_form = tk.Frame(w_edit, bg="#FAFAFA")
            frame_form.pack(fill=tk.X, padx=25)

            tk.Label(frame_form, text="Phân quyền vai trò mới:", font=("Arial", 9, "bold"), bg="#FAFAFA").pack(anchor="w", pady=(2, 2))

            role_var = tk.StringVar(value=target_role)
            f_roles = tk.Frame(frame_form, bg="#FAFAFA")
            f_roles.pack(anchor="w", pady=(0, 6))

            # Admin Tổng có quyền TƯỚC QUYỀN (Admin -> Staff) hoặc THĂNG QUYỀN (Staff -> Admin)
            if curr_is_super and not target_is_super:
                rb_staff = tk.Radiobutton(f_roles, text="Staff (Nhân viên thường)", variable=role_var, value="Staff", bg="#FAFAFA", font=("Arial", 10))
                rb_staff.pack(anchor="w")
                rb_admin = tk.Radiobutton(f_roles, text="Admin (Quản trị viên)", variable=role_var, value="Admin", bg="#FAFAFA", font=("Arial", 10))
                rb_admin.pack(anchor="w")
            elif target_is_super:
                tk.Label(f_roles, text="Admin Tổng (Toàn quyền hệ thống - Không thể hạ quyền)", font=("Arial", 9, "bold"), bg="#FAFAFA", fg="#C62828").pack(anchor="w")
            else:
                tk.Label(f_roles, text="Staff (Nhân viên) - Admin thường không thể nâng cấp lên Admin", font=("Arial", 9, "italic"), bg="#FAFAFA", fg="#666").pack(anchor="w")

            tk.Label(frame_form, text="Mật khẩu mới (bỏ trống nếu giữ nguyên):", font=("Arial", 9, "bold"), bg="#FAFAFA").pack(anchor="w", pady=(4, 2))
            ent_new_pw = tk.Entry(frame_form, font=("Arial", 11), show="*")
            ent_new_pw.pack(fill=tk.X, pady=(0, 10))

            def do_save():
                new_role = role_var.get()
                new_pw = ent_new_pw.get().strip()

                is_demote = (target_role == "Admin" and new_role == "Staff")
                is_promote = (target_role == "Staff" and new_role == "Admin")

                def execute_save():
                    auth.update_user(target_u, new_role=new_role if not target_is_super else None, new_password=new_pw if new_pw else None)
                    load_users()
                    w_edit.destroy()
                    if is_demote:
                        messagebox.showinfo("Thành công", f"Đã TƯỚC QUYỀN Quản trị viên của '{target_u}'!\nTài khoản này hiện là Nhân viên (Staff).", parent=win)
                    elif is_promote:
                        messagebox.showinfo("Thành công", f"Đã THĂNG QUYỀN Quản trị viên cho '{target_u}' thành công!", parent=win)
                    else:
                        messagebox.showinfo("Thành công", f"Đã cập nhật tài khoản '{target_u}' thành công!", parent=win)

                if is_demote:
                    if not messagebox.askyesno("Xác nhận tước quyền", f"Cảnh báo: Bạn có chắc chắn muốn TƯỚC QUYỀN Quản trị viên của '{target_u}' và chuyển về Nhân viên (Staff)?", parent=w_edit):
                        return
                    SecurityHelper.verify_admin_pin(w_edit, execute_save)
                elif is_promote:
                    SecurityHelper.verify_admin_pin(w_edit, execute_save)
                else:
                    if (target_role == "Admin" or target_is_super) and new_pw:
                        SecurityHelper.verify_admin_pin(w_edit, execute_save)
                    else:
                        execute_save()

            tk.Button(w_edit, text="LƯU THAY ĐỔI", bg="#1976D2", fg="white", font=("Arial", 10, "bold"), command=do_save, pady=3).pack(fill=tk.X, padx=25, pady=(4, 8))

        def del_user():
            sel = listbox.curselection()
            if not sel: return
            u = listbox.get(sel[0]).split(" - ")[0].strip()
            users = auth.get_all_users()
            user_data = users.get(u, {})
            target_is_super = AuthManager.is_super_admin(u)
            target_role = user_data.get("role", "Staff")

            # 1. Tuyệt đối không thể xóa Admin Tổng
            if target_is_super:
                messagebox.showerror("Bị từ chối", f"Không thể xóa tài khoản Admin Tổng ('{u}') của hệ thống!", parent=win)
                return

            # 2. Không thể tự xóa chính mình khi đang thao tác
            if u == curr_u:
                messagebox.showerror("Bị từ chối", "Không thể xóa tài khoản bạn đang đăng nhập!", parent=win)
                return

            # 3. Admin thường không có quyền xóa Admin khác
            if target_role == "Admin" and not curr_is_super:
                messagebox.showerror("Bị từ chối", f"Bạn là Admin thường, không có quyền xóa Quản trị viên khác ('{u}')!\nChỉ Admin Tổng mới có quyền xóa tài khoản Admin.", parent=win)
                return

            def proceed_del():
                if auth.delete_user(u):
                    load_users()
                    messagebox.showinfo("Thành công", f"Đã xóa tài khoản '{u}'!", parent=win)

            if target_role == "Admin":
                SecurityHelper.verify_admin_pin(win, proceed_del)
            else:
                if messagebox.askyesno("Xác nhận", f"Bạn có chắc muốn xóa nhân viên '{u}'?", parent=win):
                    proceed_del()

        def reset_pw():
            sel = listbox.curselection()
            if not sel: return
            u = listbox.get(sel[0]).split(" - ")[0].strip()
            users = auth.get_all_users()
            user_data = users.get(u, {})
            target_is_super = AuthManager.is_super_admin(u)

            # 1. Admin thường không thể đổi mật khẩu Admin Tổng
            if target_is_super and not curr_is_super and curr_u != u:
                messagebox.showerror("Bị từ chối", f"Bạn không có quyền đổi mật khẩu của Admin Tổng ('{u}')!", parent=win)
                return

            # 2. Admin thường không thể đổi mật khẩu Admin khác
            if user_data.get("role") == "Admin" and not curr_is_super and curr_u != u:
                messagebox.showerror("Bị từ chối", f"Bạn không có quyền đổi mật khẩu của Quản trị viên khác ('{u}')!\nChỉ Admin Tổng mới có quyền này.", parent=win)
                return

            def proceed_reset():
                new_p = simpledialog.askstring("Đổi mật khẩu", f"Nhập mật khẩu mới cho '{u}':", parent=win)
                if new_p:
                    auth.reset_password(u, new_p)
                    auth.clear_reset_request(u)
                    load_users()
                    messagebox.showinfo("Thành công", f"Đã đổi mật khẩu cho '{u}' thành công!", parent=win)

            if user_data.get("role") == "Admin" or target_is_super:
                SecurityHelper.verify_admin_pin(win, proceed_reset)
            else:
                proceed_reset()

        btn_frame = tk.Frame(win, bg="#f4f4f4")
        btn_frame.pack(pady=(8, 10))
        tk.Button(btn_frame, text="Thêm NV", bg="#4CAF50", fg="white", font=("Arial", 10, "bold"), command=add_user).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Sửa NV", bg="#2196F3", fg="white", font=("Arial", 10, "bold"), command=edit_user).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Xóa NV", bg="#f44336", fg="white", font=("Arial", 10, "bold"), command=del_user).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Đổi Mật Khẩu", bg="#FF9800", fg="white", font=("Arial", 10, "bold"), command=reset_pw).pack(side=tk.LEFT, padx=5)
        
    def cleanup(self):
        """Dọn dẹp các timer ngầm và unbind sự kiện chuột/phím trước khi đăng xuất hoặc đóng ứng dụng"""
        self._is_active = False
        if hasattr(self, '_init_timer_ids') and self._init_timer_ids:
            for tid in self._init_timer_ids:
                try:
                    self.root.after_cancel(tid)
                except Exception:
                    pass
            self._init_timer_ids.clear()

        if hasattr(self, '_weather_timer_id') and self._weather_timer_id:
            try:
                self.root.after_cancel(self._weather_timer_id)
            except Exception:
                pass
            self._weather_timer_id = None

        if hasattr(self, '_sensor_timer_id') and self._sensor_timer_id:
            try:
                self.root.after_cancel(self._sensor_timer_id)
            except Exception:
                pass
            self._sensor_timer_id = None

        for win_attr in ('_sensor_queue_win', '_shortcuts_win', '_user_guide_win'):
            win_ref = getattr(self, win_attr, None)
            if win_ref:
                try:
                    win_ref.destroy()
                except Exception:
                    pass
                setattr(self, win_attr, None)

        try:
            self.root.config(menu="")
        except Exception:
            pass
        if getattr(self, '_menubar', None):
            try:
                self._menubar.destroy()
            except Exception:
                pass
            self._menubar = None
            self._help_menu = None

        try:
            self.root.unbind_all("<MouseWheel>")
        except Exception:
            pass
        try:
            self.root.unbind_all("<KeyPress>")
        except Exception:
            pass
        try:
            self.root.unbind("<Return>")
        except Exception:
            pass

    def _setup_menu_bar(self):
        """Khởi tạo thanh Menu chuẩn ở góc trên cùng bên trái với mục Trợ giúp."""
        self._menubar = tk.Menu(self.root, tearoff=0)
        self._help_menu = tk.Menu(self._menubar, tearoff=0)
        self._help_menu.add_command(
            label="Danh sách phím tắt   (F2)",
            command=self.open_shortcuts_window
        )
        self._help_menu.add_command(
            label="Hướng dẫn sử dụng   (F1)",
            command=self.open_user_guide_window
        )
        self._menubar.add_cascade(label="Trợ giúp", menu=self._help_menu)
        self.root.config(menu=self._menubar)

    def _register_global_shortcuts(self):
        """Đăng ký bộ phím tắt toàn cục dựa trên SHORTCUT_SPECS để đồng bộ 100% với tài liệu."""
        self.root.bind_all("<KeyPress>", self._on_global_shortcut)

    def _on_global_shortcut(self, event):
        """Bộ điều phối phím tắt dùng chung: khớp đúng 1 nguồn SHORTCUT_SPECS, an toàn khi gõ tiếng Việt & hộp thoại modal."""
        if not getattr(self, "_is_active", True):
            return
        try:
            if not self.root.winfo_exists():
                return
            if self.root.grab_current() is not None:
                return
        except Exception:
            return

        widget = getattr(event, "widget", None)
        try:
            ev_top = widget.winfo_toplevel() if widget else self.root
        except Exception:
            return

        allowed_tops = {self.root}
        for attr in ("_sensor_queue_win", "_shortcuts_win", "_user_guide_win"):
            w = getattr(self, attr, None)
            if w is not None:
                try:
                    if w.winfo_exists():
                        allowed_tops.add(w)
                except Exception:
                    pass
        if ev_top not in allowed_tops:
            return

        state = getattr(event, "state", 0) or 0
        # Bỏ qua nếu đang giữ phím Alt (tránh xung đột Alt+F4 / phím menu hệ thống)
        if state & 0x20000:
            return

        ctrl_pressed = bool(state & 0x4)
        keysym_l = (getattr(event, "keysym", "") or "").lower()
        keycode = getattr(event, "keycode", -1)

        for spec in SHORTCUT_SPECS:
            if spec["ctrl"] != ctrl_pressed:
                continue
            target_sym = spec["keysym"]
            is_match = (keysym_l == target_sym) or (len(target_sym) == 1 and keycode == spec["keycode"])
            if is_match:
                handler = getattr(self, spec["handler"], None)
                if callable(handler):
                    handler(*spec.get("args", ()))
                return "break"

    def _focus_search_box(self):
        """Đưa con trỏ lên ô Tìm BS trên thanh công cụ để tra nhanh biển số (Ctrl+F)."""
        if hasattr(self, "entry_search") and self.entry_search.winfo_exists():
            self.root.lift()
            self.entry_search.focus_force()
            self.entry_search.selection_range(0, tk.END)

    def _handle_escape_shortcut(self):
        """Đóng nhanh cửa sổ trợ giúp/hàng chờ đang mở hoặc bỏ tiêu điểm ô nhập (Esc)."""
        for attr in ("_shortcuts_win", "_user_guide_win", "_sensor_queue_win"):
            win_ref = getattr(self, attr, None)
            if win_ref is not None:
                try:
                    if win_ref.winfo_exists():
                        if attr == "_sensor_queue_win":
                            self._update_sensor_queue_detail = None
                            self._sensor_queue_tree = None
                            self._sensor_queue_lbls = {}
                        win_ref.destroy()
                        setattr(self, attr, None)
                        return
                except Exception:
                    setattr(self, attr, None)
        if hasattr(self, "canvas") and self.canvas.winfo_exists():
            self.canvas.focus_set()

    def _center_helper_window(self, win, win_w: int, win_h: int):
        """Căn giữa cửa sổ trợ giúp theo cửa sổ chính."""
        win.update_idletasks()
        self.root.update_idletasks()
        rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
        rw, rh = max(900, self.root.winfo_width()), max(600, self.root.winfo_height())
        x = max(10, rx + (rw - win_w) // 2)
        y = max(10, ry + (rh - win_h) // 2)
        win.geometry(f"{win_w}x{win_h}+{x}+{y}")

    def _open_external_doc_file(self, filename: str, parent_win):
        """Mở tệp tài liệu .md bằng trình xem mặc định của hệ thống."""
        fpath = get_doc_file_path(filename)
        if not os.path.isfile(fpath):
            messagebox.showwarning("Không tìm thấy tệp", f"Chưa tìm thấy tệp:\n{fpath}", parent=parent_win)
            return
        try:
            os.startfile(fpath)
        except Exception as e:
            messagebox.showinfo("Đường dẫn tệp", f"Tệp nằm tại:\n{fpath}\n\n(Chi tiết mở nhanh: {e})", parent=parent_win)

    def open_shortcuts_window(self):
        """Cửa sổ xem Danh sách phím tắt đồng bộ 100% với SHORTCUT_SPECS (F2)."""
        existing = getattr(self, "_shortcuts_win", None)
        if existing:
            try:
                if existing.winfo_exists():
                    existing.deiconify()
                    existing.lift()
                    existing.focus_force()
                    return
            except Exception:
                self._shortcuts_win = None

        win = tk.Toplevel(self.root)
        win.title("Danh Sách Phím Tắt Hệ Thống (F2)")
        win.configure(bg="#ECEFF1")
        win.minsize(720, 480)
        win.transient(self.root)
        self._shortcuts_win = win
        self._center_helper_window(win, 820, 560)

        f_hdr = tk.Frame(win, bg="#0D47A1", padx=14, pady=9)
        f_hdr.pack(side=tk.TOP, fill=tk.X)
        tk.Label(
            f_hdr,
            text="DANH SÁCH PHÍM TẮT HỆ THỐNG",
            font=("Arial", 11, "bold"),
            fg="white",
            bg="#0D47A1"
        ).pack(anchor="w")
        tk.Label(
            f_hdr,
            text="Phím tắt hoạt động trực tiếp trên màn hình chính (đồng bộ với DANH_SACH_PHIM_TAT.md).",
            font=("Arial", 8, "italic"),
            fg="#BBDEFB",
            bg="#0D47A1"
        ).pack(anchor="w", pady=(2, 0))

        def close_win():
            self._shortcuts_win = None
            try:
                win.destroy()
            except Exception:
                pass

        f_bot = tk.Frame(win, bg="#CFD8DC", padx=12, pady=8, relief="ridge", bd=1)
        f_bot.pack(side=tk.BOTTOM, fill=tk.X)
        tk.Button(
            f_bot,
            text="Mở tệp DANH_SACH_PHIM_TAT.md",
            command=lambda: self._open_external_doc_file("DANH_SACH_PHIM_TAT.md", win),
            bg="#1565C0",
            fg="white",
            font=("Arial", 8, "bold"),
            padx=9,
            pady=4,
            cursor="hand2"
        ).pack(side=tk.LEFT)
        tk.Button(
            f_bot,
            text="Đóng (Esc)",
            command=close_win,
            bg="#607D8B",
            fg="white",
            font=("Arial", 8, "bold"),
            padx=12,
            pady=4,
            cursor="hand2"
        ).pack(side=tk.RIGHT)

        f_ctx = tk.LabelFrame(win, text=" THAO TÁC NGỮ CẢNH & LƯU Ý ", font=("Arial", 9, "bold"), bg="white", fg="#37474F", padx=10, pady=6)
        f_ctx.pack(side=tk.BOTTOM, fill=tk.X, padx=12, pady=(4, 6))
        for op, desc in CONTEXT_SHORTCUT_NOTES:
            tk.Label(f_ctx, text=f"• {op}: {desc}", font=("Arial", 8), bg="white", fg="#37474F", anchor="w", justify="left").pack(fill=tk.X, pady=1)

        f_tbl = tk.Frame(win, bg="white", padx=12, pady=6)
        f_tbl.pack(fill=tk.BOTH, expand=True)

        cols = ("Key", "Group", "Action", "Desc")
        tree = ttk.Treeview(f_tbl, columns=cols, show="headings", height=12)
        for cid, cname, cw, anc in [
            ("Key", "Phím tắt", 115, tk.CENTER),
            ("Group", "Nhóm chức năng", 145, tk.W),
            ("Action", "Chức năng thực tế", 185, tk.W),
            ("Desc", "Mô tả tác dụng", 320, tk.W),
        ]:
            tree.heading(cid, text=cname)
            tree.column(cid, width=cw, anchor=anc)

        for idx, spec in enumerate(SHORTCUT_SPECS):
            tag = "even" if idx % 2 == 0 else "odd"
            tree.insert("", tk.END, values=(spec["key_label"], spec["group"], spec["action_name"], spec["description"]), tags=(tag,))

        tree.tag_configure("even", background="#FFFFFF")
        tree.tag_configure("odd", background="#F5F7FA")

        sb = ttk.Scrollbar(f_tbl, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        win.protocol("WM_DELETE_WINDOW", close_win)

    def open_user_guide_window(self):
        """Cửa sổ đọc Hướng dẫn sử dụng đọc trực tiếp từ tệp HUONG_DAN_CAI_DAT_VA_SU_DUNG.md (F1)."""
        existing = getattr(self, "_user_guide_win", None)
        if existing:
            try:
                if existing.winfo_exists():
                    existing.deiconify()
                    existing.lift()
                    existing.focus_force()
                    return
            except Exception:
                self._user_guide_win = None

        win = tk.Toplevel(self.root)
        win.title("Hướng Dẫn Cài Đặt & Sử Dụng Hệ Thống (F1)")
        win.configure(bg="#ECEFF1")
        win.minsize(740, 500)
        win.transient(self.root)
        self._user_guide_win = win
        self._center_helper_window(win, 860, 600)

        f_hdr = tk.Frame(win, bg="#00695C", padx=14, pady=9)
        f_hdr.pack(side=tk.TOP, fill=tk.X)
        tk.Label(
            f_hdr,
            text="HƯỚNG DẪN SỬ DỤNG SMART PARKING SYSTEM",
            font=("Arial", 11, "bold"),
            fg="white",
            bg="#00695C"
        ).pack(anchor="w")

        fallback_guide = generate_shortcuts_markdown()
        guide_text, doc_path = load_doc_content("HUONG_DAN_CAI_DAT_VA_SU_DUNG.md", fallback_text=fallback_guide)
        tk.Label(
            f_hdr,
            text=f"Nguồn tài liệu: {os.path.basename(doc_path)}",
            font=("Arial", 8, "italic"),
            fg="#B2DFDB",
            bg="#00695C"
        ).pack(anchor="w", pady=(2, 0))

        def close_win():
            self._user_guide_win = None
            try:
                win.destroy()
            except Exception:
                pass

        f_bot = tk.Frame(win, bg="#CFD8DC", padx=12, pady=8, relief="ridge", bd=1)
        f_bot.pack(side=tk.BOTTOM, fill=tk.X)
        tk.Button(
            f_bot,
            text="Mở tệp HUONG_DAN_CAI_DAT_VA_SU_DUNG.md",
            command=lambda: self._open_external_doc_file("HUONG_DAN_CAI_DAT_VA_SU_DUNG.md", win),
            bg="#00695C",
            fg="white",
            font=("Arial", 8, "bold"),
            padx=9,
            pady=4,
            cursor="hand2"
        ).pack(side=tk.LEFT)
        tk.Button(
            f_bot,
            text="Xem Danh sách phím tắt (F2)",
            command=self.open_shortcuts_window,
            bg="#1565C0",
            fg="white",
            font=("Arial", 8, "bold"),
            padx=9,
            pady=4,
            cursor="hand2"
        ).pack(side=tk.LEFT, padx=(6, 0))
        tk.Button(
            f_bot,
            text="Đóng (Esc)",
            command=close_win,
            bg="#607D8B",
            fg="white",
            font=("Arial", 8, "bold"),
            padx=12,
            pady=4,
            cursor="hand2"
        ).pack(side=tk.RIGHT)

        f_search = tk.Frame(win, bg="#ECEFF1", padx=12, pady=6)
        f_search.pack(side=tk.TOP, fill=tk.X)
        tk.Label(f_search, text="Tìm nhanh trong hướng dẫn:", font=("Arial", 9, "bold"), bg="#ECEFF1", fg="#37474F").pack(side=tk.LEFT, padx=(0, 6))
        ent_find = tk.Entry(f_search, font=("Arial", 9), width=28)
        ent_find.pack(side=tk.LEFT, padx=(0, 6))
        lbl_find_res = tk.Label(f_search, text="", font=("Arial", 8, "italic"), bg="#ECEFF1", fg="#546E7A")
        lbl_find_res.pack(side=tk.RIGHT)

        f_body = tk.Frame(win, bg="white", padx=12, pady=6)
        f_body.pack(fill=tk.BOTH, expand=True)

        txt = tk.Text(f_body, wrap=tk.WORD, font=("Segoe UI", 10), bg="white", fg="#212121", padx=12, pady=10, relief="groove", bd=1)
        sb = ttk.Scrollbar(f_body, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        txt.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        txt.tag_configure("h1", font=("Segoe UI", 13, "bold"), foreground="#0D47A1", spacing1=6, spacing3=4)
        txt.tag_configure("h2", font=("Segoe UI", 11, "bold"), foreground="#00695C", spacing1=8, spacing3=3)
        txt.tag_configure("h3", font=("Segoe UI", 10, "bold"), foreground="#E65100", spacing1=6, spacing3=2)
        txt.tag_configure("bold", font=("Segoe UI", 10, "bold"))
        txt.tag_configure("code", font=("Consolas", 9, "bold"), background="#F5F5F5", foreground="#B71C1C")
        txt.tag_configure("hit", background="#FFF59D", foreground="#000000")

        import re
        in_code_block = False
        for raw_line in guide_text.splitlines():
            line = raw_line.rstrip()
            if line.strip().startswith("```"):
                in_code_block = not in_code_block
                continue
            if in_code_block:
                txt.insert(tk.END, f"    {line}\n", "code")
            elif line.startswith("# "):
                txt.insert(tk.END, line[2:] + "\n", "h1")
            elif line.startswith("## "):
                txt.insert(tk.END, line[3:] + "\n", "h2")
            elif line.startswith("### "):
                txt.insert(tk.END, line[4:] + "\n", "h3")
            elif line.strip() == "---":
                txt.insert(tk.END, "─" * 70 + "\n", "code")
            else:
                parts = re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", line)
                for p in parts:
                    if p.startswith("**") and p.endswith("**") and len(p) > 4:
                        txt.insert(tk.END, p[2:-2], "bold")
                    elif p.startswith("`") and p.endswith("`") and len(p) > 2:
                        txt.insert(tk.END, p[1:-1], "code")
                    else:
                        txt.insert(tk.END, p)
                txt.insert(tk.END, "\n")
        txt.config(state="disabled")

        def search_in_guide(event=None):
            txt.tag_remove("hit", "1.0", tk.END)
            kw = ent_find.get().strip()
            if not kw:
                lbl_find_res.config(text="")
                return
            idx_start = "1.0"
            count = 0
            first_hit = None
            while True:
                pos = txt.search(kw, idx_start, stopindex=tk.END, nocase=1)
                if not pos:
                    break
                end_pos = f"{pos}+{len(kw)}c"
                txt.tag_add("hit", pos, end_pos)
                if first_hit is None:
                    first_hit = pos
                count += 1
                idx_start = end_pos
            if first_hit:
                txt.see(first_hit)
                lbl_find_res.config(text=f"Tìm thấy {count} vị trí khớp", fg="#2E7D32")
            else:
                lbl_find_res.config(text="Không tìm thấy từ khóa", fg="#C62828")

        ent_find.bind("<KeyRelease>", search_in_guide)
        tk.Button(f_search, text="Tìm", command=search_in_guide, bg="#00695C", fg="white", font=("Arial", 8, "bold"), padx=10, cursor="hand2").pack(side=tk.LEFT)
        win.protocol("WM_DELETE_WINDOW", close_win)

    def logout(self):
        """Xử lý đăng xuất: Dọn dẹp tài nguyên và chuyển về màn hình Login"""
        if messagebox.askyesno("Xác nhận", "Bạn có chắc chắn muốn đăng xuất để đổi ca/tài khoản?", parent=self.root):
            self.cleanup()
            if self.on_logout:
                self.on_logout()
            else:
                self.root.destroy()
                self.root.quit()