import tkinter as tk
from tkinter import messagebox, ttk, filedialog, simpledialog
import random
import json
import os

from managers.parking_manager import ParkingManager
from ai_core.knn_classifier import KNNClassifier
from models.vehicle import MiniCar, StandardCar, LargeCar, Motorbike
from config import ADMIN_MASTER_KEY, ADMIN_PIN_CODE
from utils.security import SecurityManager
from utils.extensions import ExchangeRateAPI, DataValidator, AuthManager

class SmartParkingApp:
    def __init__(self, root, user_role="Staff"):
        self.root = root
        self.user_role = user_role
        self.root.title(f"Smart Parking System - Xin chào: {user_role}")
        
        
        # --- CĂN GIỮA MÀN HÌNH CHÍNH ---
        app_width = 1200
        app_height = 800
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = int((screen_width / 2) - (app_width / 2))
        y = int((screen_height / 2) - (app_height / 2))
        self.root.geometry(f"{app_width}x{app_height}+{x}+{y}")

        self.manager = ParkingManager()
        self.ai_model = KNNClassifier(k=3)
        self.current_floor = 'A'

        # --- 1. THANH CÔNG CỤ TRÊN CÙNG ---
        self.frame_top = tk.Frame(self.root, bg="#333", pady=10, padx=10)
        self.frame_top.pack(side=tk.TOP, fill=tk.X)
        
        tk.Label(self.frame_top, text="Ca trực:", fg="white", bg="#333", font=("Arial", 11, "bold")).pack(side=tk.LEFT, padx=(0,5))
        self.combo_shift = ttk.Combobox(self.frame_top, values=["Ca Sáng (06h-14h)", "Ca Chiều (14h-22h)", "Ca Đêm (22h-06h)"], state="readonly", width=15)
        self.combo_shift.current(0)
        self.combo_shift.pack(side=tk.LEFT, padx=5)

        tk.Button(self.frame_top, text="Tầng A", command=lambda: self.switch_floor('A'), bg="white").pack(side=tk.LEFT, padx=10)
        tk.Button(self.frame_top, text="Tầng B", command=lambda: self.switch_floor('B'), bg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(self.frame_top, text="Tầng C", command=lambda: self.switch_floor('C'), bg="white").pack(side=tk.LEFT, padx=5)
        
        tk.Button(self.frame_top, text="🚪 Đăng xuất", command=self.logout, bg="#F44336", fg="white", font=("Arial", 10, "bold")).pack(side=tk.RIGHT, padx=10)

        tk.Button(self.frame_top, text="🔍 Tìm xe thất lạc", command=self.find_lost_car, bg="#FFC107").pack(side=tk.RIGHT, padx=5)
        self.entry_search = tk.Entry(self.frame_top, font=("Arial", 11), width=15)
        self.entry_search.pack(side=tk.RIGHT, padx=5)
        tk.Label(self.frame_top, text="Biển số:", fg="white", bg="#333").pack(side=tk.RIGHT)

        # --- 2. KHU VỰC TREEVIEW LỊCH SỬ ---
        self.frame_bottom = tk.Frame(self.root, height=180)
        self.frame_bottom.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=10)
        
        cols = ("Time", "Action", "Ticket", "Plate", "Slot", "Type", "Fee")
        self.tree = ttk.Treeview(self.frame_bottom, columns=cols, show="headings", height=7)
        for col, width, text in zip(cols, [100, 100, 100, 150, 80, 150, 100], ["Thời gian", "Hành động", "Mã vé", "Biển số", "Vị trí", "Loại xe", "Thu tiền"]):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor=tk.CENTER)
        self.tree.pack(fill=tk.BOTH, expand=True)

        # --- 3. KHU VỰC GIỮA ---
        self.frame_middle = tk.Frame(self.root)
        self.frame_middle.pack(fill=tk.BOTH, expand=True)

        self.frame_map = tk.Frame(self.frame_middle, width=800, bg="white")
        self.frame_map.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.canvas = tk.Canvas(self.frame_map, bg="white")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.draw_floor(self.current_floor)

        self.frame_control = tk.Frame(self.frame_middle, width=320, bg="#f2f2f2", padx=20, pady=20)
        self.frame_control.pack(side=tk.RIGHT, fill=tk.Y)

        tk.Label(self.frame_control, text="Cơ chế hoạt động:", bg="#f2f2f2", fg="red", font=("Arial", 10, "bold")).pack(anchor="w")
        self.combo_type = ttk.Combobox(self.frame_control, values=["🤖 Tự động (Dùng AI)", "🏍️ Xe máy", "🚗 Xe cỡ nhỏ", "🚙 Xe tiêu chuẩn", "🚐 Xe cỡ lớn"], state="readonly")
        self.combo_type.current(0)
        self.combo_type.pack(fill=tk.X, pady=(0, 10))
        self.combo_type.bind("<<ComboboxSelected>>", self.toggle_input_mode)

        tk.Label(self.frame_control, text="Camera ALPR (Biển số):", bg="#f2f2f2", fg="blue").pack(anchor="w")
        self.entry_plate = tk.Entry(self.frame_control, font=("Arial", 12))
        self.entry_plate.pack(fill=tk.X, pady=(0, 5))
        
        tk.Button(self.frame_control, text="📡 Giả lập Cảm biến Barie", bg="#FF9800", fg="white", command=self.simulate_sensor).pack(fill=tk.X, pady=(0, 10))

        tk.Label(self.frame_control, text="Dài (mm):", bg="#f2f2f2").pack(anchor="w")
        self.entry_length = tk.Entry(self.frame_control, font=("Arial", 12))
        self.entry_length.pack(fill=tk.X, pady=(0, 5))
        
        tk.Label(self.frame_control, text="Rộng (mm):", bg="#f2f2f2").pack(anchor="w")
        self.entry_width = tk.Entry(self.frame_control, font=("Arial", 12))
        self.entry_width.pack(fill=tk.X, pady=(0, 15))

        tk.Button(self.frame_control, text="1. Quét AI & Tự động xếp chỗ", bg="#4CAF50", fg="white", font=("Arial", 11, "bold"), command=self.handle_checkin).pack(fill=tk.X, pady=(0, 10))
        tk.Button(self.frame_control, text="🎫 Đăng ký Vé tháng", bg="#9C27B0", fg="white", font=("Arial", 11, "bold"), command=self.register_monthly).pack(fill=tk.X, pady=(0, 10))
        tk.Button(self.frame_control, text="✏️ Cập nhật Biển số (Sửa)", bg="#2196F3", fg="white", font=("Arial", 11, "bold"), command=self.update_license_plate).pack(fill=tk.X, pady=(0, 15))

        # --- PHÂN QUYỀN ADMIN ---
        if self.user_role == "Admin":
            tk.Button(self.frame_control, text="👥 Quản lý Nhân viên", bg="#9C27B0", fg="white", font=("Arial", 10, "bold"), command=self.manage_users).pack(fill=tk.X, pady=(0, 10))
            tk.Button(self.frame_control, text="🔐 Chốt ca: Giải mã Doanh thu", bg="#795548", fg="white", font=("Arial", 10, "bold"), command=self.decrypt_audit_logs).pack(fill=tk.X, pady=(0, 10))
            tk.Button(self.frame_control, text="📥 Xuất Báo Cáo CSV", bg="#607D8B", fg="white", command=self.export_csv).pack(fill=tk.X, side=tk.BOTTOM, pady=(0, 5))
        
        tk.Button(self.frame_control, text="Thanh toán Kiosk (Ra cổng)", bg="#f44336", fg="white", font=("Arial", 11, "bold"), command=self.handle_checkout).pack(fill=tk.X, side=tk.BOTTOM, pady=(0, 5))

    # ================= LOGIC GIAO DIỆN & NGHIỆP VỤ =================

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

    def switch_floor(self, floor):
        self.current_floor = floor
        self.draw_floor(self.current_floor)

    def update_treeview(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for log in reversed(self.manager.history):
            self.tree.insert("", "end", values=log)

    def simulate_sensor(self):
        if "Tự động" not in self.combo_type.get():
            messagebox.showinfo("Thông báo", "Đang ở chế độ Nhập tay, cảm biến tự động đã bị vô hiệu hóa.")
            return
        self.entry_length.delete(0, tk.END)
        self.entry_length.insert(0, str(random.choice([3200, 3500, 4400, 4700, 5200])))
        self.entry_width.delete(0, tk.END)
        self.entry_width.insert(0, str(random.choice([1600, 1750, 1800, 1900])))
        self.entry_plate.delete(0, tk.END)
        self.entry_plate.insert(0, f"{random.randint(11, 99)}A-{random.randint(100,999)}.{random.randint(10,99)}")

    def draw_floor(self, floor_prefix):
        self.canvas.delete("all")
        self.canvas.create_text(350, 20, text=f"SƠ ĐỒ TẦNG {floor_prefix} (Trạm Kiosk - Click ô để chọn)", font=("Arial", 14, "bold"))
        self.canvas.create_rectangle(50, 35, 150, 65, fill="#4CAF50"); self.canvas.create_text(100, 50, text="⬇ CỔNG VÀO", fill="white")
        self.canvas.create_rectangle(530, 470, 630, 500, fill="#f44336"); self.canvas.create_text(580, 485, text="⬇ CỔNG RA", fill="white")

        x_start, y_start, slot_w, slot_h, padding = 50, 80, 100, 80, 20
        for i in range(1, 21):
            row, col = (i - 1) // 5, (i - 1) % 5
            x1 = x_start + col * (slot_w + padding)
            y1 = y_start + row * (slot_h + padding)
            slot_id = f"{floor_prefix}{i:02d}"
            
            slot_data = self.manager.slots[slot_id]
            color = "#FF9999" if slot_data.is_occupied else ("#87CEFA" if slot_data.slot_type == "compact" else "#90EE90")
                
            self.canvas.create_rectangle(x1, y1, x1+slot_w, y1+slot_h, fill=color, outline="black", tags=(slot_id,))
            self.canvas.create_text(x1 + slot_w/2, y1 + slot_h/2, text=slot_id, font=("Arial", 12, "bold"), tags=(slot_id,))
            self.canvas.tag_bind(slot_id, "<Button-1>", lambda event, sid=slot_id: self.handle_slot_click(sid))

    def handle_checkin(self):
        plate = self.entry_plate.get().strip().upper()
        manual = self.combo_type.get()
        if not plate: return messagebox.showwarning("Lỗi", "Vui lòng nhập biển số xe!")
        
        if not DataValidator.check_plate(plate):
            return messagebox.showerror("Lỗi Regex", "Biển số sai định dạng!\nQuy tắc: 2 số + 1 chữ + '-' + 3/4 số.\nVí dụ: 41A-872.51 hoặc 59P1-123.45")

        if manual == "🤖 Tự động (Dùng AI)":
            try:
                car_type = self.ai_model.predict(float(self.entry_length.get()), float(self.entry_width.get()))
            except: 
                return messagebox.showerror("Lỗi", "Vui lòng nhập kích thước hoặc dùng nút Giả lập cảm biến!")
        else:
            car_type = "Motorbike" if "Xe máy" in manual else ("MiniCar" if "nhỏ" in manual else ("StandardCar" if "tiêu chuẩn" in manual else "LargeCar"))

        if car_type == "MiniCar": vehicle = MiniCar(plate)
        elif car_type == "StandardCar": vehicle = StandardCar(plate)
        elif car_type == "LargeCar": vehicle = LargeCar(plate)
        else: vehicle = Motorbike(plate)
            
        allocated_slot = self.manager.auto_allocate_slot(vehicle)
        if not allocated_slot: return messagebox.showerror("Lỗi", "Bãi đỗ xe đã quá tải!")
            
        self.manager.check_in(vehicle, allocated_slot)
        if allocated_slot[0] != self.current_floor: self.switch_floor(allocated_slot[0])
        else: self.draw_floor(self.current_floor)
            
        self.update_treeview()
        self.entry_plate.delete(0, tk.END)
        messagebox.showinfo("Thành công", f"[{vehicle.ticket_code}] Mời xe {plate} tiến vào ô {allocated_slot}")

    def update_license_plate(self):
        """Chức năng Update (Chữ 'U' trong CRUD) và kiểm tra Regex"""
        slot_id = simpledialog.askstring("Sửa thông tin", "Nhập Vị trí ô đỗ cần sửa (VD: A01):")
        if not slot_id or slot_id.upper() not in self.manager.slots:
            return messagebox.showerror("Lỗi", "Vị trí ô đỗ không hợp lệ!")
            
        slot = self.manager.slots[slot_id.upper()]
        if not slot.is_occupied:
            return messagebox.showinfo("Thông báo", "Ô đỗ này hiện đang trống, không có xe để sửa!")
            
        new_plate = simpledialog.askstring("Sửa thông tin", f"Xe hiện tại: {slot.current_vehicle.license_plate}\nNhập biển số mới (VD: 41A-123.45):")
        if new_plate:
            new_plate = new_plate.strip().upper()
            if not DataValidator.check_plate(new_plate):
                return messagebox.showerror("Lỗi Regex", "Biển số sai định dạng!\nQuy tắc: 2 số + 1 chữ + '-' + 3/4 số.\nVí dụ: 41A-872.51")
            
            slot.current_vehicle.license_plate = new_plate
            self.manager.save_state()
            self.update_treeview()
            messagebox.showinfo("Thành công", f"Đã cập nhật biển số mới thành: {new_plate}")

    def handle_slot_click(self, slot_id):
        slot_data = self.manager.slots[slot_id]
        plate = self.entry_plate.get().strip().upper()
        
        if slot_data.is_occupied:
            car = slot_data.current_vehicle
            messagebox.showinfo(f"Thông tin ô {slot_id}", f"Xe đang đỗ:\n- Biển số: {car.license_plate}\n- Mã vé: {car.ticket_code}\n- Loại: {car.__class__.__name__}")
            return

        if not plate:
            messagebox.showinfo(f"Ô {slot_id}", f"Ô này đang TRỐNG (Loại: {slot_data.slot_type}).\n(Hãy nhập biển số ở khung bên phải rồi click vào đây nếu muốn ép xe vào ô này!)")
            return
            
        if not DataValidator.check_plate(plate):
            return messagebox.showerror("Lỗi Regex", "Biển số sai định dạng!\nVí dụ: 41A-872.51")

        manual = self.combo_type.get()
        if manual == "🤖 Tự động (Dùng AI)":
            try: car_type = self.ai_model.predict(float(self.entry_length.get()), float(self.entry_width.get()))
            except: car_type = "StandardCar"
        else:
            car_type = "Motorbike" if "Xe máy" in manual else ("MiniCar" if "nhỏ" in manual else ("StandardCar" if "tiêu chuẩn" in manual else "LargeCar"))

        if car_type == "MiniCar": vehicle = MiniCar(plate)
        elif car_type == "StandardCar": vehicle = StandardCar(plate)
        elif car_type == "LargeCar": vehicle = LargeCar(plate)
        else: vehicle = Motorbike(plate)

        if self.manager.check_in(vehicle, slot_id):
            self.draw_floor(self.current_floor)
            self.update_treeview()
            self.entry_plate.delete(0, tk.END)
            messagebox.showinfo("Thành công", f"[{vehicle.ticket_code}] Đã xếp xe {plate} vào ô {slot_id} theo chỉ định thủ công!")
        else:
            messagebox.showerror("Lỗi", "Không thể đỗ vào ô này!")

    def handle_checkout(self):
        win = tk.Toplevel(self.root)
        win.title("Kiosk Thanh Toán Tự Động")
        
        kiosk_width = 420
        kiosk_height = 320
        screen_width = win.winfo_screenwidth()
        screen_height = win.winfo_screenheight()
        x = int((screen_width / 2) - (kiosk_width / 2))
        y = int((screen_height / 2) - (kiosk_height / 2))
        win.geometry(f"{kiosk_width}x{kiosk_height}+{x}+{y}")
        
        win.config(bg="#f2f2f2")
        win.transient(self.root) 
        win.grab_set()           
        win.focus_force()        
        
        tk.Label(win, text="💳 TRẠM THANH TOÁN KIOSK", font=("Arial", 14, "bold"), bg="#f2f2f2", fg="#333").pack(pady=15)
        tk.Label(win, text="Nhập Vị trí ô đỗ cần thanh toán (VD: A01):", font=("Arial", 11), bg="#f2f2f2").pack(anchor="w", padx=40)
        
        ent = tk.Entry(win, font=("Arial", 14), justify="center")
        ent.pack(fill=tk.X, padx=40, pady=10)
        ent.focus()
        
        def process(event=None):
            sid = ent.get().upper().strip()
            if not sid: return "break"
            
            ent.delete(0, tk.END)
            
            receipt = self.manager.check_out(sid)
            if receipt:
                self.switch_floor(sid[0]) 
                self.update_treeview()
                
                # 👉 GỌI API LẤY TỶ GIÁ QUY ĐỔI VNĐ SANG USD
                rate = ExchangeRateAPI.get_usd_rate()
                usd_fee = receipt['fee_raw'] / rate if rate else 0

                msg = "HÓA ĐƠN THANH TOÁN THÀNH CÔNG\n"
                msg += f"• Mã vé: {receipt['ticket_code']}\n"
                msg += f"• Biển số: {receipt['license_plate']} | Ô: {receipt['slot_id']}\n"
                msg += f"• Thời gian gửi: {receipt['parked_hours']} giờ\n"
                # 👉 HIỂN THỊ THÊM TIỀN USD Ở ĐÂY
                msg += f"• Tổng tiền: {receipt['fee_raw']:,.0f} VNĐ (≈ ${usd_fee:,.2f})\n"
                msg += f"• Vé tháng: {'CÓ (Miễn phí)' if receipt['is_monthly'] else 'KHÔNG'}"
                
                # 👉 Thêm parent=win để hộp thoại hóa đơn không bị chìm
                messagebox.showinfo("Thành công", msg, parent=win)
            else: 
                messagebox.showerror("Lỗi", f"Ô đỗ '{sid}' hiện đang trống hoặc không hợp lệ!", parent=win)
                
            ent.focus()
            return "break"
                
        btn_confirm = tk.Button(win, text="XÁC NHẬN THANH TOÁN", bg="#f44336", fg="white", font=("Arial", 12, "bold"), height=2, command=process)
        btn_confirm.pack(fill=tk.X, padx=40, pady=20)
        win.bind('<Return>', process)

    def find_lost_car(self):
        plate = self.entry_search.get().strip()
        slot = self.manager.search_vehicle(plate)
        if slot: 
            self.switch_floor(slot[0])
            messagebox.showinfo("Tìm thấy", f"Xe biển số {plate} đang đỗ tại Tầng {slot[0]}, Vị trí {slot}!")
        else: 
            messagebox.showerror("Không thấy", f"Không tìm thấy xe {plate} trong bãi!")

    def register_monthly(self):
        plate = self.entry_plate.get().strip().upper()
        if not plate: return messagebox.showwarning("Lỗi", "Vui lòng nhập biển số để đăng ký vé tháng!")
        if not DataValidator.check_plate(plate):
            return messagebox.showerror("Lỗi Regex", "Biển số sai định dạng!\nVí dụ: 41A-872.51")
        self.manager.monthly_passes.add(plate)
        messagebox.showinfo("Thành công", f"Đã cấp thẻ Vé tháng thành công cho biển số {plate}!")

    def decrypt_audit_logs(self):
        entered_key = simpledialog.askstring("Chốt Ca - Bảo mật Master Key", "KẾT THÚC CA TRỰC:\nYêu cầu Quản lý nhập Master Key để đối soát tài chính:", show='*')
        if not entered_key: return

        if entered_key != ADMIN_PIN_CODE and entered_key != ADMIN_MASTER_KEY:
            messagebox.showerror("Từ chối truy cập", "❌ Xác thực thất bại! Khóa riêng tư không chính xác.")
            return

        if not os.path.exists("financial_records.json"):
            messagebox.showinfo("Thông báo", "Chưa có dữ liệu giao dịch nào để đối soát.")
            return

        with open("financial_records.json", "r", encoding="utf-8") as f:
            records = json.load(f)

        tampered_logs = []
        actual_revenue = 0

        for rec in records:
            try:
                decrypted_fee = float(SecurityManager.decrypt_data(rec['fee_encrypted']))
                actual_revenue += decrypted_fee
                if float(rec['fee_raw']) != decrypted_fee:
                    tampered_logs.append(
                        f"⚠️ Xe: {rec['license_plate']} (Lúc {rec['checkout_time']})\n"
                        f"   - Nhân viên báo cáo: {rec['fee_raw']} VNĐ\n"
                        f"   - Hệ thống giải mã: {decrypted_fee} VNĐ"
                    )
            except:
                tampered_logs.append(f"⚠️ Lỗi giải mã tại xe {rec['license_plate']} (File có thể bị hỏng nặng).")

        if tampered_logs:
            msg = "🚨 PHÁT HIỆN GIAN LẬN SỬA FILE DỮ LIỆU!\n" + "="*40 + "\n"
            msg += "\n".join(tampered_logs)
            msg += f"\n\n💵 Doanh thu THỰC TẾ phải thu là: {actual_revenue:,.0f} VNĐ"
            messagebox.showerror("BÁO ĐỘNG ĐỎ - KIỂM TOÁN THẤT BẠI", msg)
        else:
            msg = "✅ KIỂM TOÁN THÀNH CÔNG: KHÔNG PHÁT HIỆN GIAN LẬN!\n" + "="*40 + "\n"
            msg += f"• Tổng doanh thu khớp với hệ thống: {actual_revenue:,.0f} VNĐ\n"
            msg += "• Toàn bộ dữ liệu tài chính trong file JSON được bảo toàn nguyên vẹn."
            messagebox.showinfo("Kiểm toán Doanh thu bảo mật", msg)

    def export_csv(self):
        file_path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if file_path:
            self.manager.export_shift_report(file_path, self.combo_shift.get())
            messagebox.showinfo("Xuất Báo Cáo", f"Đã xuất thành công báo cáo {self.combo_shift.get()} ra file CSV!")

    def manage_users(self):
        """Giao diện Thêm/Xóa/Sửa Nhân viên & Reset Password dành cho Admin"""
        from utils.extensions import AuthManager
        auth = AuthManager()
        win = tk.Toplevel(self.root)
        win.title("Quản lý Tài khoản & Phân quyền")
        win.geometry("450x400")
        
        # 👉 3 DÒNG NÀY GIÚP KHÓA MÀN HÌNH CHÍNH VÀ GIỮ CỬA SỔ NỔI LÊN TRÊN
        win.transient(self.root)
        win.grab_set()
        win.focus_force()
        
        tk.Label(win, text="DANH SÁCH TÀI KHOẢN", font=("Arial", 12, "bold")).pack(pady=10)
        listbox = tk.Listbox(win, width=50, height=10, font=("Arial", 11))
        listbox.pack(pady=5)

        def load_users():
            listbox.delete(0, tk.END)
            users = auth.get_all_users()
            for u, data in users.items():
                listbox.insert(tk.END, f"{u} - {data['role']}")

        load_users()

        # Hiển thị cảnh báo nếu có NV quên mật khẩu
        reqs = auth.get_reset_requests()
        if reqs:
            tk.Label(win, text=f"⚠️ Có nhân viên yêu cầu cấp lại Pass: {', '.join(reqs)}", fg="red", font=("Arial", 10, "bold")).pack()

        def add_user():
            # 👉 THÊM parent=win ĐỂ HỘP THOẠI KHÔNG BỊ CHÌM
            u = simpledialog.askstring("Thêm", "Tên tài khoản mới:", parent=win)
            if not u: return
            p = simpledialog.askstring("Thêm", "Mật khẩu:", parent=win)
            if p and auth.add_user(u, p):
                load_users()
                messagebox.showinfo("Thành công", f"Đã thêm nhân viên '{u}'!", parent=win)
            else:
                messagebox.showerror("Lỗi", "Tài khoản đã tồn tại hoặc không hợp lệ!", parent=win)

        def del_user():
            sel = listbox.curselection()
            if not sel: return
            u = listbox.get(sel[0]).split(" - ")[0]
            if auth.delete_user(u):
                load_users()
                messagebox.showinfo("Thành công", f"Đã xóa tài khoản '{u}'!", parent=win)
            else:
                messagebox.showerror("Lỗi", "Không thể xóa tài khoản Admin gốc!", parent=win)

        def reset_pw():
            sel = listbox.curselection()
            if not sel: return
            u = listbox.get(sel[0]).split(" - ")[0]
            # 👉 THÊM parent=win
            new_p = simpledialog.askstring("Reset", f"Nhập mật khẩu mới cho '{u}':", parent=win)
            if new_p:
                auth.reset_password(u, new_p)
                auth.clear_reset_request(u)
                messagebox.showinfo("Thành công", "Đã đổi mật khẩu thành công!", parent=win)

        btn_frame = tk.Frame(win)
        btn_frame.pack(pady=15)
        tk.Button(btn_frame, text="➕ Thêm NV", bg="#4CAF50", fg="white", font=("Arial", 10, "bold"), command=add_user).pack(side=tk.LEFT, padx=10)
        tk.Button(btn_frame, text="🗑️ Xóa NV", bg="#f44336", fg="white", font=("Arial", 10, "bold"), command=del_user).pack(side=tk.LEFT, padx=10)
        tk.Button(btn_frame, text="🔑 Đặt lại Pass", bg="#FF9800", fg="white", font=("Arial", 10, "bold"), command=reset_pw).pack(side=tk.LEFT, padx=10)
        
    def logout(self):
        """Xử lý đăng xuất: Đóng màn hình hiện tại và bật lại màn hình Login"""
        if messagebox.askyesno("Xác nhận", "Bạn có chắc chắn muốn đăng xuất để đổi ca/tài khoản?", parent=self.root):
            self.root.destroy() # Đóng cửa sổ bãi xe hiện tại
            
            # Khởi động lại file main.py (màn hình đăng nhập)
            import subprocess
            import sys
            subprocess.Popen([sys.executable, "main.py"])