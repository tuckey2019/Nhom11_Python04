

import os
import sys

# Xử lý đường dẫn động cho PyInstaller
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Cấu hình thư mục dữ liệu
DATA_DIR = os.path.join(BASE_DIR, 'data')
BACKUP_DIR = os.path.join(DATA_DIR, 'backup')

# Tạo thư mục tự động nếu chưa có
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(BACKUP_DIR, exist_ok=True)

# Tên các file JSON
FILE_USERS = os.path.join(DATA_DIR, 'users.json')
FILE_SLOTS = os.path.join(DATA_DIR, 'parking_slots.json')
FILE_RECORDS = os.path.join(DATA_DIR, 'parking_records.json')
FILE_CAR_DATA = os.path.join(DATA_DIR, 'car_dataset.json')
FILE_AUDIT = os.path.join(DATA_DIR, 'audit_logs.json')
KEY_FILE = os.path.join(DATA_DIR, 'secret.key') # Chứa khóa AES

FILE_SLOTS = "slots_state.json"
FILE_LOGS = "audit_logs.json"
ADMIN_MASTER_KEY = "PARKING_SYSTEM_SECURE_MASTER_KEY_2026_@XYZ"
ADMIN_PIN_CODE = "9999"
SUPER_ADMIN_USERS = ["admin"]  # Chỉ duy nhất tài khoản 'admin' là Admin Tổng (Toàn quyền)

# Cấu hình gửi Email OTP thật qua Google SMTP
SMTP_GMAIL_USER = "susilun119@gmail.com"
SMTP_GMAIL_APP_PASSWORD = "qvqizodqjyihoonw" # Mật khẩu ứng dụng Google App Password của bạn
ADMIN_EMAIL = SMTP_GMAIL_USER if SMTP_GMAIL_USER else "admin.parking@gmail.com"

WEATHER_DISCOUNT_PERCENT = 0.30  # Giảm 30%: Bồi thường khi thời tiết xấu mà hết chỗ trong nhà (buộc đỗ ngoài sân)
WEATHER_INCIDENTAL_DISCOUNT_PERCENT = 0.20  # Giảm 20% (15-20%): Hỗ trợ rủi ro thời tiết xấu phát sinh khi đỗ ngoài sân

# Cấu hình thanh toán VietQR Ngân hàng (Khách quét mã tự động điền đúng số tiền và nội dung hóa đơn)
BANK_ID = "MBBank"                   # Tên hiển thị ngân hàng (MBBank, Vietcombank, Techcombank, ACB, BIDV, VPBank...)
BANK_BIN = "970422"                  # Mã BIN chuẩn Napas (970422: MBBank, 970436: VCB, 970407: TCB, 970415: VietinBank, 970418: BIDV, 970416: ACB)
BANK_ACCOUNT_NO = "0987654321"       # Số tài khoản ngân hàng của bạn (có thể thay bằng số tài khoản thật của bạn)
BANK_ACCOUNT_NAME = "SMART PARKING CO" # Tên chủ tài khoản ngân hàng
