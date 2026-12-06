import tkinter as tk
from tkinter import messagebox
from gui.main_window import SmartParkingApp
from utils.extensions import AuthManager

def start_login():
    root = tk.Tk()
    root.title("Đăng nhập Hệ thống Smart Parking")
    root.geometry("400x320")
    
    auth = AuthManager()

    tk.Label(root, text="🔐 SMART PARKING V1", font=("Arial", 16, "bold"), pady=20).pack()
    
    tk.Label(root, text="Tài khoản:").pack()
    entry_user = tk.Entry(root, font=("Arial", 12))
    entry_user.pack(pady=5)
    
    tk.Label(root, text="Mật khẩu:").pack()
    entry_pass = tk.Entry(root, font=("Arial", 12), show="*")
    entry_pass.pack(pady=5)

    def do_login(event=None):
        role = auth.login(entry_user.get().strip(), entry_pass.get().strip())
        if role:
            messagebox.showinfo("Thành công", f"Đăng nhập thành công!\nVai trò: {role}")
            root.destroy()
            main_window = tk.Tk()
            
            # Ép giao diện chính nổi lên sau khi đăng nhập thành công
            main_window.lift()
            main_window.attributes('-topmost', True)
            main_window.after_idle(main_window.attributes, '-topmost', False)
            
            SmartParkingApp(main_window, user_role=role) 
            main_window.mainloop()
        else:
            messagebox.showerror("Lỗi", "Tài khoản hoặc mật khẩu không chính xác!")

    def do_forgot_pass():
        user = entry_user.get().strip()
        if not user:
            messagebox.showwarning("Cảnh báo", "Vui lòng nhập Tên tài khoản trước khi bấm Quên mật khẩu!")
            return
        auth.request_reset(user)
        messagebox.showinfo("Đã gửi", f"Đã gửi yêu cầu cấp lại mật khẩu cho '{user}' đến Quản trị viên.")

    tk.Button(root, text="ĐĂNG NHẬP", bg="#4CAF50", fg="white", font=("Arial", 12, "bold"), command=do_login).pack(pady=(10, 5))
    # Nút báo quên mật khẩu dành cho nhân viên
    tk.Button(root, text="Quên mật khẩu?", fg="blue", bg="#f0f0f0", borderwidth=0, font=("Arial", 10, "underline"), command=do_forgot_pass).pack(pady=5)
    
    root.bind('<Return>', do_login)
    
    # 👉 3 DÒNG LỆNH ÉP CỬA SỔ ĐĂNG NHẬP NỔI LÊN TRÊN CÙNG
    root.lift()
    root.attributes('-topmost', True)
    root.after_idle(root.attributes, '-topmost', False)

    root.mainloop()

if __name__ == "__main__":
    start_login()