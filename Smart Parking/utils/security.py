
import hashlib
import os
from cryptography.fernet import Fernet
from config import KEY_FILE

class SecurityManager:
    @staticmethod
    def hash_password(password: str) -> str:
        """Băm mật khẩu bằng thuật toán SHA-256"""
        return hashlib.sha256(password.encode()).hexdigest()

    @staticmethod
    def get_aes_key():
        """Tự động tạo hoặc đọc khóa AES"""
        if not os.path.exists(KEY_FILE):
            key = Fernet.generate_key()
            with open(KEY_FILE, 'wb') as f:
                f.write(key)
        else:
            with open(KEY_FILE, 'rb') as f:
                key = f.read()
        return key

    @staticmethod
    def encrypt_data(data: str) -> str:
        """Mã hóa chuỗi (Ví dụ: Doanh thu)"""
        fernet = Fernet(SecurityManager.get_aes_key())
        return fernet.encrypt(data.encode()).decode()

    @staticmethod
    def decrypt_data(encrypted_data: str) -> str:
        """Giải mã chuỗi"""
        fernet = Fernet(SecurityManager.get_aes_key())
        return fernet.decrypt(encrypted_data.encode()).decode()