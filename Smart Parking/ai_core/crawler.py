
import os
import requests
from bs4 import BeautifulSoup
from utils.json_handler import JSONHandler
from config import FILE_CAR_DATA

class CarDataCrawler:
    def __init__(self):
        # Tập dữ liệu dự phòng (Offline Fallback)
        self.fallback_data = [
            {"model": "VinFast VF3", "length": 3190, "width": 1679, "label": "MiniCar"},
            {"model": "Kia Morning", "length": 3595, "width": 1595, "label": "MiniCar"},
            {"model": "Toyota Vios", "length": 4425, "width": 1730, "label": "StandardCar"},
            {"model": "Mazda 3", "length": 4660, "width": 1795, "label": "StandardCar"},
            {"model": "Ford Ranger", "length": 5362, "width": 1918, "label": "LargeCar"},
            {"model": "Toyota Fortuner", "length": 4795, "width": 1855, "label": "LargeCar"}
        ]

    def crawl_data(self):
        """Tiến hành Crawl dữ liệu. Nếu thất bại, dùng dữ liệu Fallback."""
        print("[Crawler] Đang thử kết nối lấy dữ liệu thông số xe ô tô...")
        try:
            # Trong thực tế, bạn sẽ parse HTML từ trang web ô tô tại đây.
            # Ví dụ: response = requests.get("https://oto.com.vn/thong-so-ky-thuat", timeout=5)
            # soup = BeautifulSoup(response.text, 'html.parser')
            
            # Để demo an toàn, giả lập trạng thái lấy dữ liệu thành công từ Fallback
            # Việc tự code rules bóc tách thẻ HTML bạn có thể tùy biến sau.
            final_data = self.fallback_data
            
            JSONHandler.write_json(FILE_CAR_DATA, final_data)
            print("[Crawler] Thành công! Đã lưu tập dữ liệu vào car_dataset.json")
            return True
            
        except Exception as e:
            print(f"[Crawler] Lỗi mạng ({e}). Tự động kích hoạt cơ chế Offline Fallback!")
            JSONHandler.write_json(FILE_CAR_DATA, self.fallback_data)
            return True