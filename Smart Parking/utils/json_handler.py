
import json
import os
import shutil
from datetime import datetime
from config import BACKUP_DIR, FILE_AUDIT

class JSONHandler:
    @staticmethod
    def log_audit(action: str):
        """Ghi vết các thao tác quan trọng"""
        log_entry = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {action}\n"
        with open(FILE_AUDIT, 'a', encoding='utf-8') as f:
            f.write(log_entry)

    @staticmethod
    def read_json(file_path: str) -> dict:
        """Đọc file JSON an toàn"""
        if not os.path.exists(file_path):
            return {}
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError:
            return {}

    @staticmethod
    def write_json(file_path: str, data: dict, log_action: str = None):
        """Ghi JSON kèm cơ chế tự động Backup (.bak)"""
        if os.path.exists(file_path):
            # Tạo tên file backup: parking_slots_20260823.bak
            filename = os.path.basename(file_path).split('.')[0]
            date_str = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_path = os.path.join(BACKUP_DIR, f"{filename}_{date_str}.bak")
            shutil.copy(file_path, backup_path)
            
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
            
        if log_action:
            JSONHandler.log_audit(log_action)