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
                "admin": {"password_hash": hashlib.sha256("admin123".encode()).hexdigest(), "role": "Admin"},
                "staff": {"password_hash": hashlib.sha256("staff123".encode()).hexdigest(), "role": "Staff"}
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

    def add_user(self, username, password, role="Staff"):
        users = self.get_all_users()
        if username in users: return False
        users[username] = {"password_hash": hashlib.sha256(password.encode()).hexdigest(), "role": role}
        self.save_users(users)
        return True

    def delete_user(self, username):
        users = self.get_all_users()
        if username in users and username != "admin":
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
        reqs = self.get_reset_requests()
        if username not in reqs:
            reqs.append(username)
            with open(self.requests_file, "w", encoding="utf-8") as f:
                json.dump(reqs, f)

    def get_reset_requests(self):
        if os.path.exists(self.requests_file):
            with open(self.requests_file, "r", encoding="utf-8") as f:
                try: return json.load(f)
                except: pass
        return []

    def clear_reset_request(self, username):
        reqs = self.get_reset_requests()
        if username in reqs:
            reqs.remove(username)
            with open(self.requests_file, "w", encoding="utf-8") as f:
                json.dump(reqs, f)


class ExchangeRateAPI:
    @staticmethod
    def get_usd_rate():
        """Lấy tỷ giá USD/VND từ API và lưu JSON (Thỏa mãn Mục 2.4)"""
        try:
            url = "https://api.exchangerate-api.com/v4/latest/USD"
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                data = response.json()
                with open("exchange_rate.json", "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=4)
                return data["rates"].get("VND", 25000)
        except: pass
        return 25000 # Tỷ giá mặc định nếu mất mạng


class DataValidator:
    @staticmethod
    def check_plate(plate):
        """Kiểm tra Regex biển số (VD: 41A-872.51 hoặc 59P1-123.45)"""
        pattern = r"^\d{2}[A-Z0-9]{1,2}-\d{3,4}(\.\d{2})?$"
        return re.match(pattern, plate) is not None