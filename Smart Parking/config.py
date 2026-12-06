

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