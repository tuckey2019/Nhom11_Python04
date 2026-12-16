import tkinter as tk
from tkinter import messagebox
from gui.main_window import SmartParkingApp
from utils.extensions import AuthManager, SecurityHelper

def show_login_ui(root):
    # 1. Hủy bỏ mọi sự kiện chuột/phím từ phiên làm việc trước
    try:
        root.unbind_all("<MouseWheel>")
    except Exception:
        pass
    try:
        root.unbind('<Return>')
    except Exception:
        pass

    # 2. Dọn dẹp toàn bộ widget con của phiên trước
    for widget in root.winfo_children():
        try:
            widget.destroy()
        except Exception:
            pass

    # 3. QUAN TRỌNG: Mở khóa kích thước cũ từ SmartParkingApp (minsize 1000x600)
    screen_w = root.winfo_screenwidth()
    screen_h = root.winfo_screenheight()
    root.resizable(True, True)
    root.minsize(0, 0)
    root.maxsize(screen_w, screen_h)

    # 4. Kích thước chuẩn cửa sổ đăng nhập & CĂN GIỮA MÀN HÌNH MÁY TÍNH
    login_w = 420
    login_h = 440
    pos_x = max(10, int((screen_w - login_w) / 2))
    pos_y = max(10, int((screen_h - login_h) / 2))
    root.title("Đăng nhập Hệ thống Smart Parking")
    root.geometry(f"{login_w}x{login_h}+{pos_x}+{pos_y}")
    root.update_idletasks()
    root.resizable(False, False)
    root.config(bg="#ECEFF1")

    # 5. Khung Card đăng nhập đặt CHÍNH GIỮA CỬA SỔ
    card = tk.Frame(root, bg="white", padx=28, pady=22, relief="groove", bd=1)
    card.place(relx=0.5, rely=0.5, anchor="center")

    auth = AuthManager()

    tk.Label(card, text="HỆ THỐNG SMART PARKING", font=("Arial", 14, "bold"), bg="white", fg="#0D47A1").pack(pady=(0, 2))
    tk.Label(card, text="Quản lý bãi đỗ xe thông minh & tự động hóa", font=("Arial", 8, "italic"), bg="white", fg="#78909C").pack(pady=(0, 14))
    
    tk.Label(card, text="Tài khoản:", font=("Arial", 10, "bold"), bg="white", fg="#37474F").pack(anchor="w")
    entry_user = tk.Entry(card, font=("Arial", 11), justify="center", width=24)
    entry_user.pack(pady=(2, 8))
    entry_user.focus()
    
    tk.Label(card, text="Mật khẩu:", font=("Arial", 10, "bold"), bg="white", fg="#37474F").pack(anchor="w")
    entry_pass = tk.Entry(card, font=("Arial", 11), show="*", justify="center", width=24)
    entry_pass.pack(pady=(2, 2))

    # Cảnh báo Caps Lock thời gian thực
    lbl_caps = tk.Label(card, text="", font=("Arial", 8, "bold"), bg="white", fg="#E65100")
    lbl_caps.pack(pady=(2, 6))

    def check_caps(event=None):
        if SecurityHelper.is_capslock_on():
            lbl_caps.config(text="Cảnh báo: Phím Caps Lock đang BẬT!")
        else:
            lbl_caps.config(text="")

    entry_pass.bind("<KeyRelease>", check_caps)
    entry_pass.bind("<FocusIn>", check_caps)
    entry_user.bind("<KeyRelease>", check_caps)
    check_caps()

    def do_login(event=None):
        u_name = entry_user.get().strip()
        p_word = entry_pass.get().strip()

        # Kiểm tra các trường hợp bỏ trống
        if not u_name and not p_word:
            messagebox.showwarning("Cảnh báo", "Vui lòng nhập Tên tài khoản và Mật khẩu!", parent=root)
            entry_user.focus()
            return
        if not u_name:
            messagebox.showwarning("Cảnh báo", "Vui lòng nhập Tên tài khoản!", parent=root)
            entry_user.focus()
            return
        if not p_word:
            messagebox.showwarning("Cảnh báo", "Vui lòng nhập Mật khẩu!", parent=root)
            entry_pass.focus()
            return

        role = auth.login(u_name, p_word)
        if role:
            display_role = "Admin Tổng (Super Admin)" if AuthManager.is_super_admin(u_name) else role
            messagebox.showinfo("Thành công", f"Đăng nhập thành công!\nTài khoản: {u_name}\nVai trò: {display_role}", parent=root)
            
            try:
                root.unbind('<Return>')
            except Exception:
                pass
            for widget in root.winfo_children():
                try:
                    widget.destroy()
                except Exception:
                    pass
            
            # Mở khóa kích thước để SmartParkingApp có thể phóng to toàn màn hình
            root.resizable(True, True)
            root.minsize(0, 0)
            
            # Tải giao diện SmartParkingApp ngay trên root (không lồng mainloop)
            SmartParkingApp(root, user_role=role, current_user=u_name, on_logout=lambda: show_login_ui(root))
        else:
            messagebox.showerror("Lỗi", "Tài khoản hoặc mật khẩu không chính xác!", parent=root)

    def do_forgot_pass():
        user = entry_user.get().strip()
        if not user:
            messagebox.showwarning("Cảnh báo", "Vui lòng nhập Tên tài khoản trước khi bấm Quên mật khẩu!", parent=root)
            entry_user.focus()
            return
            
        success, msg = auth.request_reset(user)
        if success:
            messagebox.showinfo("Đã gửi yêu cầu", msg, parent=root)
        else:
            messagebox.showerror("Lỗi yêu cầu", msg, parent=root)

    tk.Button(card, text="ĐĂNG NHẬP", bg="#2E7D32", fg="white", font=("Arial", 11, "bold"), width=20, pady=5, cursor="hand2", command=do_login).pack(pady=(0, 6))
    tk.Button(card, text="Quên mật khẩu?", fg="#1976D2", bg="white", borderwidth=0, font=("Arial", 9, "underline"), cursor="hand2", command=do_forgot_pass).pack()
    
    root.bind('<Return>', do_login)
    
    def activate_window():
        try:
            root.lift()
            root.focus_force()
            entry_user.focus_force()
            entry_user.focus_set()
        except Exception:
            pass

    root.after(50, activate_window)
    root.after(150, activate_window)

def start_login():
    root = tk.Tk()
    
    # Bắt sự kiện bấm nút X trên thanh tiêu đề để thoát êm ái, giải phóng bộ nhớ Spyder ngay lập tức
    def on_close():
        root.destroy()
        root.quit()

    root.protocol("WM_DELETE_WINDOW", on_close)
    show_login_ui(root)
    root.mainloop()

if __name__ == "__main__":
    start_login()