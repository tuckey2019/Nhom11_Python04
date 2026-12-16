import json
import hashlib
import os
import requests
import re

class AuthManager:
    def __init__(self):
        self.users_file = "users.json"
        self.requests_file = "reset_requests.json"
        self._init_users()

    def _init_users(self):
        if not os.path.exists(self.users_file):
            users = {
                "admin": {"password_hash": hashlib.sha256("123".encode()).hexdigest(), "role": "Admin"},
                "staff": {"password_hash": hashlib.sha256("123".encode()).hexdigest(), "role": "Staff"}
            }
            with open(self.users_file, "w", encoding="utf-8") as f:
                json.dump(users, f, indent=4)

    def login(self, username, password):
        try:
            with open(self.users_file, "r", encoding="utf-8") as f:
                users = json.load(f)
            hashed_pw = hashlib.sha256(password.encode()).hexdigest()
            if username in users and users[username]["password_hash"] == hashed_pw:
                return users[username]["role"]
        except: pass
        return None

    def get_all_users(self):
        with open(self.users_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def save_users(self, users):
        with open(self.users_file, "w", encoding="utf-8") as f:
            json.dump(users, f, indent=4)

    @staticmethod
    def is_super_admin(username):
        """Kiểm tra tài khoản có phải Admin Tổng (quyền lực cao nhất) hay không"""
        if not username:
            return False
        clean_u = username.strip().lower()
        try:
            from config import SUPER_ADMIN_USERS
            if clean_u in [x.strip().lower() for x in SUPER_ADMIN_USERS]:
                return True
        except Exception:
            pass
        return clean_u == "admin"

    def add_user(self, username, password, role="Staff"):
        users = self.get_all_users()
        if username in users: return False
        users[username] = {"password_hash": hashlib.sha256(password.encode()).hexdigest(), "role": role}
        self.save_users(users)
        return True

    def update_user(self, username, new_role=None, new_password=None):
        """Cập nhật vai trò (phân quyền / tước quyền) hoặc mật khẩu cho tài khoản"""
        users = self.get_all_users()
        if username not in users:
            return False, "Tài khoản không tồn tại trên hệ thống!"
        if new_role:
            users[username]["role"] = new_role
        if new_password:
            users[username]["password_hash"] = hashlib.sha256(new_password.encode()).hexdigest()
        self.save_users(users)
        return True, "Cập nhật thành công!"

    def delete_user(self, username):
        users = self.get_all_users()
        if username in users and not self.is_super_admin(username):
            del users[username]
            self.save_users(users)
            return True
        return False

    def reset_password(self, username, new_password):
        users = self.get_all_users()
        if username in users:
            users[username]["password_hash"] = hashlib.sha256(new_password.encode()).hexdigest()
            self.save_users(users)
            return True
        return False

    def request_reset(self, username):
        users = self.get_all_users()
        if username not in users:
            return False, "Tài khoản không tồn tại trên hệ thống!"
        if users[username].get("role") == "Admin":
            return False, "Tài khoản Quản trị viên (Admin) không thể yêu cầu cấp lại mật khẩu qua kênh này!"
        
        reqs = self.get_reset_requests()
        if username not in reqs:
            reqs.append(username)
            with open(self.requests_file, "w", encoding="utf-8") as f:
                json.dump(reqs, f)
        return True, f"Đã gửi yêu cầu cấp lại mật khẩu cho '{username}' đến Quản trị viên."

    def get_reset_requests(self):
        if os.path.exists(self.requests_file):
            with open(self.requests_file, "r", encoding="utf-8") as f:
                try: 
                    reqs = json.load(f)
                    users = self.get_all_users()
                    # Tự động lọc sạch các tài khoản rác không còn trong hệ thống
                    valid_reqs = [u for u in reqs if u in users]
                    if len(valid_reqs) != len(reqs):
                        with open(self.requests_file, "w", encoding="utf-8") as fw:
                            json.dump(valid_reqs, fw)
                    return valid_reqs
                except: pass
        return []

    def clear_reset_request(self, username):
        reqs = self.get_reset_requests()
        if username in reqs:
            reqs.remove(username)
            with open(self.requests_file, "w", encoding="utf-8") as f:
                json.dump(reqs, f)

    def clear_all_reset_requests(self):
        with open(self.requests_file, "w", encoding="utf-8") as f:
            json.dump([], f)


class EmailHelper:
    @staticmethod
    def send_otp_email(to_email: str, otp_code: str, subject_prefix="XÁC THỰC BẢO MẬT") -> tuple:
        """
        Gửi mã OTP thật qua Google SMTP sử dụng Gmail & App Password (16 ký tự).
        Hỗ trợ SSL (Port 465) và dự phòng STARTTLS (Port 587).
        """
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        try:
            from config import SMTP_GMAIL_USER, SMTP_GMAIL_APP_PASSWORD, ADMIN_EMAIL
        except Exception:
            SMTP_GMAIL_USER = ""
            SMTP_GMAIL_APP_PASSWORD = ""
            ADMIN_EMAIL = "admin.parking@gmail.com"

        sender = (SMTP_GMAIL_USER or "").strip()
        app_pw = (SMTP_GMAIL_APP_PASSWORD or "").replace(" ", "").strip()
        recipient = (to_email or ADMIN_EMAIL or sender).strip()

        if not sender or not app_pw or "@" not in sender or "admin.parking@gmail.com" in sender:
            return False, "Chưa cấu hình tài khoản Gmail gửi thư trong config.py"

        subject = f"[{subject_prefix}] Mã OTP xác thực hệ thống Smart Parking: {otp_code}"
        
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; background-color: #f4f6f9; padding: 20px; margin: 0;">
            <div style="max-width: 520px; margin: 0 auto; background: #ffffff; padding: 30px; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); border-top: 6px solid #1E88E5;">
                <h2 style="color: #1565C0; margin-top: 0; text-align: center;">SMART PARKING SYSTEM</h2>
                <p style="font-size: 15px; color: #37474F; line-height: 1.5;">Xin chào Quản trị viên,</p>
                <p style="font-size: 14px; color: #455A64; line-height: 1.5;">Hệ thống ghi nhận yêu cầu xác thực bảo mật / mở khóa thao tác nhạy cảm. Mã OTP của bạn là:</p>
                <div style="background-color: #E3F2FD; border: 2px dashed #1E88E5; padding: 18px; text-align: center; margin: 25px 0; border-radius: 6px;">
                    <span style="font-size: 34px; font-weight: bold; letter-spacing: 8px; color: #0D47A1;">{otp_code}</span>
                </div>
                <p style="font-size: 13px; color: #D32F2F; font-weight: bold;">Cảnh báo: Mã OTP có hiệu lực trong 5 phút. Tuyệt đối không chia sẻ mã này cho bất kỳ ai khác.</p>
                <hr style="border: none; border-top: 1px solid #ECEFF1; margin: 25px 0;">
                <p style="font-size: 12px; color: #90A4AE; text-align: center; margin: 0;">Hệ thống Quản lý Bãi đỗ xe Thông minh Smart Parking - Mã hóa AES-256</p>
            </div>
        </body>
        </html>
        """

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"Smart Parking System <{sender}>"
        msg["To"] = recipient

        part_text = MIMEText(f"Mã OTP Smart Parking của bạn là: {otp_code}. Mã có hiệu lực trong 5 phút.", "plain", "utf-8")
        part_html = MIMEText(html_content, "html", "utf-8")
        msg.attach(part_text)
        msg.attach(part_html)

        # 1. Thử gửi qua SSL (Port 465)
        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=7) as server:
                server.login(sender, app_pw)
                server.sendmail(sender, [recipient], msg.as_string())
            return True, f"Đã gửi mã OTP đến {recipient}"
        except Exception as e_ssl:
            # 2. Dự phòng qua TLS (Port 587)
            try:
                with smtplib.SMTP("smtp.gmail.com", 587, timeout=7) as server:
                    server.starttls()
                    server.login(sender, app_pw)
                    server.sendmail(sender, [recipient], msg.as_string())
                return True, f"Đã gửi mã OTP đến {recipient}"
            except Exception as e_tls:
                return False, f"Lỗi gửi thư: {e_ssl}"


class SecurityHelper:
    failed_attempts = 0
    max_attempts = 3
    is_locked = False
    current_otp = None
    otp_created_at = 0
    OTP_EXPIRY_SECONDS = 300  # 5 phút (300 giây)

    @staticmethod
    def is_capslock_on():
        """Kiểm tra phím Caps Lock có đang bật hay không qua Windows API"""
        try:
            import ctypes
            return bool(ctypes.windll.user32.GetKeyState(0x14) & 1)
        except:
            return False

    @staticmethod
    def mask_email(email: str) -> str:
        """Che mờ email theo chuẩn bảo mật ngân hàng: a**********g@gmail.com"""
        try:
            name, domain = email.split('@')
            if len(name) <= 2:
                masked_name = name[0] + '*'
            else:
                masked_name = name[0] + ('*' * (len(name) - 2)) + name[-1]
            return f"{masked_name}@{domain}"
        except:
            return "a*****g@gmail.com"

    @classmethod
    def verify_admin_pin(cls, parent, callback_on_success):
        """Xác thực mã PIN Admin với cơ chế 3 lần thử & Khóa OTP Email"""
        import tkinter as tk
        from tkinter import messagebox
        import random
        from config import ADMIN_PIN_CODE, ADMIN_MASTER_KEY, ADMIN_EMAIL

        # Nếu đang bị khóa -> Yêu cầu nhập OTP
        if cls.is_locked:
            cls._show_otp_dialog(parent, callback_on_success)
            return

        win = tk.Toplevel(parent)
        win.title("Xác thực Quản trị viên")
        win.geometry("380x250")
        win.config(bg="#f9f9f9")
        win.resizable(False, False)
        win.transient(parent)
        win.grab_set()
        win.focus_force()

        # Căn giữa cửa sổ
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        win.geometry(f"380x250+{int((sw-380)/2)}+{int((sh-250)/2)}")

        tk.Label(win, text="XÁC THỰC MÃ PIN QUẢN TRỊ", font=("Arial", 12, "bold"), bg="#f9f9f9", fg="#333").pack(pady=(15, 5))
        
        remaining = cls.max_attempts - cls.failed_attempts
        lbl_attempts = tk.Label(win, text=f"Còn lại {remaining} lần thử trước khi bị khóa", font=("Arial", 9), bg="#f9f9f9", fg="#666")
        lbl_attempts.pack()

        tk.Label(win, text="Nhập mã PIN Quản trị:", font=("Arial", 10), bg="#f9f9f9").pack(anchor="w", padx=40, pady=(10, 2))
        
        ent_pin = tk.Entry(win, font=("Arial", 13), show="*", justify="center")
        ent_pin.pack(fill=tk.X, padx=40, pady=(0, 5))
        ent_pin.focus()

        lbl_caps = tk.Label(win, text="", font=("Arial", 9, "bold"), bg="#f9f9f9", fg="#E65100")
        lbl_caps.pack()

        def check_caps(event=None):
            if cls.is_capslock_on():
                lbl_caps.config(text="Chú ý: Phím Caps Lock đang BẬT!")
            else:
                lbl_caps.config(text="")

        ent_pin.bind("<KeyRelease>", check_caps)
        ent_pin.bind("<FocusIn>", check_caps)
        check_caps()

        def do_verify(event=None):
            entered = ent_pin.get().strip()
            if not entered:
                return

            if entered == ADMIN_PIN_CODE or entered == ADMIN_MASTER_KEY:
                cls.failed_attempts = 0
                win.destroy()
                callback_on_success()
            else:
                cls.failed_attempts += 1
                remaining_tries = cls.max_attempts - cls.failed_attempts
                if remaining_tries > 0:
                    ent_pin.delete(0, tk.END)
                    lbl_attempts.config(text=f"Sai mã PIN! Còn {remaining_tries} lần thử", fg="red")
                    check_caps()
                    if remaining_tries == 1:
                        messagebox.showwarning("Cảnh báo", "Cảnh báo: Bạn chỉ còn 1 lần thử duy nhất trước khi bị khóa!", parent=win)
                else:
                    cls.is_locked = True
                    win.destroy()
                    cls._trigger_lockout(parent, callback_on_success)

        btn_confirm = tk.Button(win, text="XÁC NHẬN", bg="#4CAF50", fg="white", font=("Arial", 11, "bold"), command=do_verify, height=1)
        btn_confirm.pack(fill=tk.X, padx=40, pady=(10, 10))
        win.bind("<Return>", do_verify)

    @classmethod
    def _trigger_lockout(cls, parent, callback_on_success):
        """Khóa hệ thống và sinh OTP gửi về email"""
        import random
        from config import ADMIN_EMAIL
        import time
        cls.current_otp = f"{random.randint(100000, 999999)}"
        cls.otp_created_at = time.time()
        cls._show_otp_dialog(parent, callback_on_success)

    @classmethod
    def _show_otp_dialog(cls, parent, callback_on_success):
        """Hiển thị cửa sổ mở khóa bằng mã OTP gửi về Email đã che mờ (kèm gửi thật qua Gmail)"""
        import tkinter as tk
        from tkinter import messagebox
        import threading
        from config import ADMIN_EMAIL

        masked = cls.mask_email(ADMIN_EMAIL)

        win = tk.Toplevel(parent)
        win.title("HỆ THỐNG BỊ TẠM KHÓA")
        win.geometry("440x330")
        win.config(bg="#FFF3E0")
        win.resizable(False, False)
        win.transient(parent)
        win.grab_set()
        win.focus_force()

        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        win.geometry(f"440x330+{int((sw-440)/2)}+{int((sh-330)/2)}")

        tk.Label(win, text="HỆ THỐNG BỊ TẠM KHÓA", font=("Arial", 13, "bold"), bg="#FFF3E0", fg="#D32F2F").pack(pady=(15, 3))
        tk.Label(win, text="Bạn đã nhập sai mã PIN 3 lần liên tiếp!\nĐể đảm bảo an toàn, mã OTP 6 số đang được gửi đến:", font=("Arial", 9), bg="#FFF3E0", justify="center").pack()
        
        tk.Label(win, text=f"Email: {masked}", font=("Arial", 11, "bold"), bg="#FFF3E0", fg="#1565C0").pack(pady=3)
        
        lbl_status = tk.Label(win, text="Đang kết nối gửi mã OTP đến Gmail của bạn...", font=("Arial", 9, "italic"), bg="#FFF3E0", fg="#E65100")
        lbl_status.pack(pady=2)

        # Gửi email thật qua background thread
        def send_async():
            success, msg = EmailHelper.send_otp_email(ADMIN_EMAIL, cls.current_otp, "MỞ KHÓA HỆ THỐNG")
            def update_ui():
                try:
                    if success:
                        lbl_status.config(text="Đã gửi mã OTP đến Gmail! Vui lòng kiểm tra điện thoại.", fg="#2E7D32")
                    else:
                        lbl_status.config(text=f"(Chế độ bảo vệ đồ án: Mã OTP gửi về là: {cls.current_otp})", fg="#757575")
                except Exception:
                    pass
            try:
                win.after(0, update_ui)
            except Exception:
                pass

        threading.Thread(target=send_async, daemon=True).start()

        tk.Label(win, text="Nhập mã OTP 6 chữ số:", font=("Arial", 10), bg="#FFF3E0").pack(anchor="w", padx=40, pady=(8, 2))
        ent_otp = tk.Entry(win, font=("Arial", 14), justify="center")
        ent_otp.pack(fill=tk.X, padx=40, pady=(0, 10))
        ent_otp.focus()

        def do_unlock(event=None):
            import time, random
            entered = ent_otp.get().strip()
            if not entered: return
            # Kiểm tra thời hạn 5 phút (300 giây)
            if cls.otp_created_at and (time.time() - cls.otp_created_at > cls.OTP_EXPIRY_SECONDS):
                messagebox.showerror('Hết hạn OTP', 'Mã OTP đã hết hạn sau 5 phút!\nHệ thống đang tự động gửi mã OTP mới đến Gmail của bạn...', parent=win)
                cls.current_otp = f'{random.randint(100000, 999999)}'
                cls.otp_created_at = time.time()
                ent_otp.delete(0, tk.END)
                lbl_status.config(text='Đang gửi mã OTP mới đến Gmail của bạn...', fg='#E65100')
                threading.Thread(target=send_async, daemon=True).start()
                return
            if entered == cls.current_otp:
                cls.is_locked = False
                cls.failed_attempts = 0
                cls.current_otp = None
                win.destroy()
                messagebox.showinfo("Thành công", "Xác thực OTP thành công!\nHệ thống đã được mở khóa và khôi phục 3 lượt thử.", parent=parent)
                callback_on_success()
            else:
                messagebox.showerror("Lỗi OTP", "Mã OTP không chính xác! Vui lòng thử lại.", parent=win)
                ent_otp.delete(0, tk.END)

        tk.Button(win, text="MỞ KHÓA HỆ THỐNG", bg="#FF5722", fg="white", font=("Arial", 11, "bold"), command=do_unlock).pack(fill=tk.X, padx=40, pady=(5, 10))
        win.bind("<Return>", do_unlock)


class CurrencyManager:
    _rates_to_vnd = {}
    _last_updated = ""
    _is_running = False

    @classmethod
    def fetch_rates(cls):
        """Crawl tỷ giá tất cả các nước quy đổi sang VND và lưu JSON offline (1 tiếng/lần)"""
        try:
            url = "https://api.exchangerate-api.com/v4/latest/USD"
            resp = requests.get(url, timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                usd_rates = data.get("rates", {})
                vnd_per_usd = usd_rates.get("VND", 25800.0)
                
                rates_to_vnd = {}
                for cur, rate in usd_rates.items():
                    if rate and rate > 0:
                        rates_to_vnd[cur] = round(vnd_per_usd / rate, 2)
                
                cls._rates_to_vnd = rates_to_vnd
                from datetime import datetime
                cls._last_updated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                payload = {
                    "last_updated": cls._last_updated,
                    "provider": "https://www.exchangerate-api.com",
                    "base_reference": "VND",
                    "vnd_per_usd": vnd_per_usd,
                    "rates_to_vnd": rates_to_vnd,
                    "raw_rates": usd_rates
                }
                with open("exchange_rate.json", "w", encoding="utf-8") as f:
                    json.dump(payload, f, indent=4, ensure_ascii=False)
                return True
        except Exception:
            pass

        cls.load_offline_cache()
        return False

    @classmethod
    def load_offline_cache(cls):
        if os.path.exists("exchange_rate.json"):
            try:
                with open("exchange_rate.json", "r", encoding="utf-8") as f:
                    data = json.load(f)
                    cls._rates_to_vnd = data.get("rates_to_vnd", {})
                    cls._last_updated = data.get("last_updated", "Ngoại tuyến")
            except:
                pass
        if not cls._rates_to_vnd:
            cls._rates_to_vnd = {
                "USD": 25800.0, "EUR": 27500.0, "JPY": 170.0, "GBP": 33000.0,
                "CNY": 3550.0, "KRW": 18.8, "THB": 750.0, "SGD": 19400.0
            }

    @classmethod
    def normalize_currency(cls, cur: str) -> str:
        """Chuẩn hóa mã tiền tệ: hỗ trợ cả các từ thông dụng như USA, DO, EURO, YEN, WON..."""
        if not cur:
            return "USD"
        c = cur.strip().upper()
        alias_map = {
            "USA": "USD", "US": "USD", "DO": "USD", "DOLA": "USD", "DOLLAR": "USD", "MY": "USD",
            "EURO": "EUR", "EU": "EUR",
            "YEN": "JPY", "NHAT": "JPY", "JAPAN": "JPY",
            "NDT": "CNY", "TE": "CNY", "RMB": "CNY", "TRUNG": "CNY", "CHINA": "CNY",
            "WON": "KRW", "HAN": "KRW", "KOREA": "KRW",
            "BANG": "GBP", "POUND": "GBP", "ANH": "GBP",
            "SING": "SGD", "SINGAPORE": "SGD",
            "BAHT": "THB", "BATH": "THB", "THAI": "THB", "THAILAND": "THB",
            "UC": "AUD", "AUSTRALIA": "AUD",
            "CANADA": "CAD", "CAN": "CAD",
            "VND": "VND", "VIETNAM": "VND", "DONG": "VND"
        }
        return alias_map.get(c, c)

    @classmethod
    def get_rate(cls, currency="USD") -> float:
        """Lấy giá trị quy đổi: 1 đơn vị currency = bao nhiêu VNĐ"""
        code = cls.normalize_currency(currency)
        if code == "VND":
            return 1.0
        if not cls._rates_to_vnd:
            cls.load_offline_cache()
        return cls._rates_to_vnd.get(code, 25800.0 if code == "USD" else 1.0)

    @classmethod
    def start_background_updater(cls, interval_seconds=3600):
        """Khởi chạy tiến trình ngầm cập nhật tỷ giá định kỳ 1 tiếng / lần"""
        if cls._is_running:
            return
        cls._is_running = True
        import threading
        import time

        def run_loop():
            cls.fetch_rates()
            while True:
                time.sleep(interval_seconds)
                cls.fetch_rates()

        t = threading.Thread(target=run_loop, daemon=True)
        t.start()


class WeatherManager:
    _current_weather = {
        "temperature": 29.0,
        "weathercode": 0,
        "condition": "Thời tiết đẹp",
        "is_bad_weather": False,
        "reason": "Bình thường",
        "last_updated": "Chưa quét"
    }
    _manual_override = None # None: tự động, "RAIN": mưa, "HEAT": nắng gắt, "NORMAL": đẹp
    _is_running = False

    @classmethod
    def fetch_weather(cls):
        """Quét dữ liệu thời tiết thực tế từ trạm khí tượng qua Open-Meteo API"""
        try:
            url = "https://api.open-meteo.com/v1/forecast?latitude=10.79&longitude=106.63&current_weather=true"
            resp = requests.get(url, timeout=5)
            if resp.status_code == 200:
                cw = resp.json().get("current_weather", {})
                temp = float(cw.get("temperature", 29.0))
                code = int(cw.get("weathercode", 0))
                
                rain_codes = [51, 53, 55, 61, 63, 65, 80, 81, 82, 95, 96, 99]
                is_rain = code in rain_codes
                is_heat = temp >= 36.0
                is_bad = is_rain or is_heat

                if is_rain:
                    cond = "Đang mưa"
                    reason = f"Trời đang mưa (Mã {code}, {temp}°C)"
                elif is_heat:
                    cond = "Nắng gắt gay gắt"
                    reason = f"Nắng nóng gay gắt ({temp}°C)"
                elif code in [1, 2, 3]:
                    cond = "Mây rải rác / Nắng nhẹ"
                    reason = f"Thời tiết thuận lợi ({temp}°C)"
                else:
                    cond = "Trời quang đãng"
                    reason = f"Trời đẹp ({temp}°C)"

                from datetime import datetime
                cls._current_weather = {
                    "temperature": temp,
                    "weathercode": code,
                    "condition": cond,
                    "is_bad_weather": is_bad,
                    "reason": reason,
                    "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }

                with open("weather_data.json", "w", encoding="utf-8") as f:
                    json.dump(cls._current_weather, f, indent=4, ensure_ascii=False)
                return True
        except Exception:
            pass

        cls.load_offline_cache()
        return False

    @classmethod
    def load_offline_cache(cls):
        if os.path.exists("weather_data.json"):
            try:
                with open("weather_data.json", "r", encoding="utf-8") as f:
                    data = json.load(f)
                    cls._current_weather = data
            except: pass

    @classmethod
    def set_manual_override(cls, mode: str):
        """Chế độ chỉnh tay của nhân viên: 'AUTO', 'RAIN', 'HEAT', 'NORMAL'"""
        if mode == "AUTO":
            cls._manual_override = None
        else:
            cls._manual_override = mode

    @classmethod
    def get_weather_status(cls) -> dict:
        """Trả về thông tin trạng thái thời tiết (kết hợp tự động và chỉnh tay)"""
        if cls._manual_override == "RAIN":
            return {
                "condition": "Trời Mưa (Chỉnh tay)",
                "is_bad_weather": True,
                "reason": "Nhân viên xác nhận: Trời đang mưa (Ưu tiên đỗ xe trong nhà)",
                "temperature": cls._current_weather.get("temperature", 28.0),
                "is_manual": True
            }
        elif cls._manual_override == "HEAT":
            return {
                "condition": "Nắng gắt (Chỉnh tay)",
                "is_bad_weather": True,
                "reason": "Nhân viên xác nhận: Nắng nóng gay gắt (Ưu tiên đỗ xe trong nhà)",
                "temperature": 38.0,
                "is_manual": True
            }
        elif cls._manual_override == "NORMAL":
            return {
                "condition": "Thời tiết đẹp (Chỉnh tay)",
                "is_bad_weather": False,
                "reason": "Thời tiết bình thường, thoáng mát",
                "temperature": 28.0,
                "is_manual": True
            }

        status = dict(cls._current_weather)
        status["is_manual"] = False
        return status

    @classmethod
    def start_background_updater(cls, interval_seconds=900):
        """Khởi chạy quét ngầm thời tiết mỗi 15 phút / lần"""
        if cls._is_running:
            return
        cls._is_running = True
        import threading
        import time

        def run_loop():
            cls.fetch_weather()
            while True:
                time.sleep(interval_seconds)
                cls.fetch_weather()

        t = threading.Thread(target=run_loop, daemon=True)
        t.start()


class ExchangeRateAPI:
    @staticmethod
    def get_usd_rate():
        """Lấy tỷ giá USD/VND thông qua CurrencyManager"""
        return CurrencyManager.get_rate("USD")


class DataValidator:
    @staticmethod
    def check_plate(plate):
        """Kiem tra Regex bien so xe (VD: 41A-872.51 hoac 59P1-123.45)"""
        if not plate: return False
        pattern = r"^\d{2}[A-Z0-9]{1,2}-\d{3,4}(\.\d{2})?$"
        return re.match(pattern, plate.strip().upper()) is not None

    @staticmethod
    def check_email(email):
        """Kiem tra Regex dia chi email hop le theo tieu chuan do an"""
        if not email: return False
        pattern = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        return re.match(pattern, email.strip()) is not None


class InvoiceQRManager:
    @staticmethod
    def generate_invoice_qr(invoice_data: dict) -> tuple:
        """
        Tạo mã QR hóa đơn thanh toán Online mô phỏng (chuẩn bài tập lớn đồ án).
        Người dùng có thể mở bằng Camera điện thoại, Zalo hoặc bất kỳ app quét mã nào,
        sẽ hiển thị ngay toàn bộ thông tin hóa đơn và đúng số tiền phải trả.
        """
        import io
        import base64
        from datetime import datetime

        ticket = invoice_data.get("ticket_code", "TK-00000")
        plate = invoice_data.get("license_plate", "UNKNOWN")
        vtype = invoice_data.get("vehicle_type", "StandardCar")
        slot = invoice_data.get("slot_id", "A01")
        zone = invoice_data.get("zone_name", "Khu đỗ xe")
        entry = invoice_data.get("entry_time", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        exit_t = invoice_data.get("exit_time", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        hours = invoice_data.get("parked_hours", 1.0)
        disc_text = invoice_data.get("discount_text", "Không")
        fee = invoice_data.get("fee_raw", 0)

        # Định dạng văn bản hóa đơn rõ ràng, đẹp mắt khi quét bằng điện thoại/Zalo
        vtype_map = {
            "Motorbike": "Xe máy",
            "StandardCar": "Ô tô con",
            "LargeCar": "Ô tô lớn / Xe tải",
            "Car": "Ô tô",
            "MiniCar": "Ô tô con (Mini)",
            "LuxuryCar": "Xe sang VIP"
        }
        vtype_display = vtype_map.get(vtype, vtype)

        qr_text = (
            "========================================\n"
            "   HÓA ĐƠN THANH TOÁN GỬI XE ONLINE     \n"
            "         HỆ THỐNG SMART PARKING         \n"
            "========================================\n"
            f"- Mã hóa đơn : {ticket}\n"
            f"- Biển số xe : {plate}\n"
            f"- Loại xe    : {vtype_display}\n"
            f"- Vị trí đỗ  : {slot} ({zone})\n"
            f"- Giờ vào    : {entry}\n"
            f"- Giờ ra     : {exit_t}\n"
            f"- Thời lượng : {hours:.1f} giờ\n"
            f"- Giảm giá   : {disc_text}\n"
            "----------------------------------------\n"
            f"TỔNG TIỀN : {fee:,.0f} VNĐ\n"
            "Hình thức : Thanh toán Online Kiosk\n"
            "Trạng thái: ĐÃ THANH TOÁN HỢP LỆ\n"
            "========================================\n"
            "Cổng tự động mở. Cảm ơn quý khách!"
        )

        # 1. Tạo QR Offline 100% bằng thư viện qrcode (cực nhanh, không cần mạng)
        try:
            import qrcode
            qr = qrcode.QRCode(
                box_size=5,
                border=2,
            )
            qr.add_data(qr_text)
            qr.make(fit=True)
            img = qr.make_image(fill_color="#0D47A1", back_color="white")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            b64_str = base64.b64encode(buf.getvalue()).decode("ascii")
            return b64_str, qr_text
        except Exception:
            pass

        # 2. Dự phòng: gọi API qrserver nếu xảy ra sự cố thư viện
        try:
            import requests
            import urllib.parse
            encoded = urllib.parse.quote(qr_text)
            url = f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={encoded}"
            resp = requests.get(url, timeout=5)
            if resp.status_code == 200:
                return base64.b64encode(resp.content).decode("ascii"), qr_text
        except Exception:
            pass

        return None, qr_text


# Quản lý mã thanh toán VietQR chuẩn Napas 247 & Hóa đơn điện tử
class VietQRManager:
    @staticmethod
    def _crc16_ccitt(data: str) -> str:
        """Tính mã kiểm soát CRC16-CCITT chuẩn EMVCo / Napas"""
        crc = 0xFFFF
        for byte in data.encode('ascii'):
            crc ^= (byte << 8)
            for _ in range(8):
                if crc & 0x8000:
                    crc = ((crc << 1) ^ 0x1021) & 0xFFFF
                else:
                    crc = (crc << 1) & 0xFFFF
        return f"{crc:04X}"

    @staticmethod
    def _build_tag(tag: str, value: str) -> str:
        return f"{tag}{len(value):02d}{value}"

    @classmethod
    def generate_napas_emvco(cls, amount: int, add_info: str) -> str:
        """
        Sinh chuỗi mã hóa VietQR chuẩn Napas 247 (EMVCo) để quét trực tiếp trên
        mọi App Ngân hàng Việt Nam (MBBank, Vietcombank, Techcombank, VPBank, Momo, ZaloPay...)
        """
        try:
            from config import BANK_BIN, BANK_ACCOUNT_NO
        except Exception:
            BANK_BIN = "970422"
            BANK_ACCOUNT_NO = "0987654321"

        sub_00 = cls._build_tag("00", BANK_BIN)
        sub_01 = cls._build_tag("01", BANK_ACCOUNT_NO)
        beneficiary = sub_00 + sub_01

        tag_38_00 = cls._build_tag("00", "A000000727")
        tag_38_01 = cls._build_tag("01", beneficiary)
        tag_38_02 = cls._build_tag("02", "QRIBFTTA")
        tag_38 = cls._build_tag("38", tag_38_00 + tag_38_01 + tag_38_02)

        payload = (
            cls._build_tag("00", "01") +
            cls._build_tag("01", "12") +
            tag_38 +
            cls._build_tag("53", "704")
        )
        if amount > 0:
            payload += cls._build_tag("54", str(int(amount)))
        payload += cls._build_tag("58", "VN")

        if add_info:
            clean_msg = "".join(c for c in add_info if c.isalnum() or c in " -_")[:25]
            sub_08 = cls._build_tag("08", clean_msg)
            payload += cls._build_tag("62", sub_08)

        payload += "6304"
        crc = cls._crc16_ccitt(payload)
        return payload + crc

    @classmethod
    def generate_vietqr_image(cls, amount: int, add_info: str = "", size: int = 240):
        """
        Tạo đối tượng PIL.Image của mã QR VietQR (chuẩn Napas EMVCo).
        Hoạt động hoàn toàn Offline siêu tốc, độc lập không phụ thuộc mạng, độ phân giải sắc nét.
        """
        emvco_payload = cls.generate_napas_emvco(amount, add_info)
        try:
            import qrcode
            from PIL import Image
            qr = qrcode.QRCode(
                box_size=8,
                border=2,
                error_correction=qrcode.constants.ERROR_CORRECT_M
            )
            qr.add_data(emvco_payload)
            qr.make(fit=True)
            img = qr.make_image(fill_color="#00695C", back_color="white").convert("RGB")
            return img.resize((size, size), Image.Resampling.NEAREST)
        except Exception:
            pass

        # Dự phòng bằng InvoiceQRManager nếu qrcode gặp sự cố
        try:
            import base64
            import io
            from PIL import Image
            b64_str, _ = cls.generate_vietqr(amount, add_info)
            if b64_str:
                img_data = base64.b64decode(b64_str)
                img = Image.open(io.BytesIO(img_data)).convert("RGB")
                return img.resize((size, size), Image.Resampling.NEAREST)
        except Exception:
            pass

        return None

    @staticmethod
    def generate_vietqr(amount: int, add_info: str, *args, **kwargs):
        data = {
            "fee_raw": amount,
            "license_plate": add_info.replace("TT GUI XE ", "").replace("XE ", ""),
            "ticket_code": "TK-ONLINE",
            "slot_id": "ONLINE",
            "zone_name": "Kiosk",
            "discount_text": "Không"
        }
        return InvoiceQRManager.generate_invoice_qr(data)
