

import math
from utils.json_handler import JSONHandler
from config import FILE_CAR_DATA

class KNNClassifier:
    def __init__(self, k=3):
        self.k = k
        self.dataset = JSONHandler.read_json(FILE_CAR_DATA)
        
    def _calculate_distance(self, point1, point2):
        """Tính khoảng cách Euclidean giữa 2 điểm (length, width)"""
        return math.sqrt((point1[0] - point2[0])**2 + (point1[1] - point2[1])**2)

    def predict(self, length: float, width: float) -> str:
        """Phân loại xe mới nhập vào dựa trên K hàng xóm gần nhất"""
        if not self.dataset:
            return "StandardCar" # Cơ chế dự phòng cuối cùng nếu mất hẳn file
            
        distances = []
        new_car_point = (length, width)
        
        # 1. Tính khoảng cách từ xe mới đến toàn bộ xe trong từ điển
        for car in self.dataset:
            known_point = (car["length"], car["width"])
            dist = self._calculate_distance(new_car_point, known_point)
            distances.append((dist, car["label"]))
            
        # 2. Sắp xếp khoảng cách từ gần nhất đến xa nhất (Áp dụng Pruning ngầm định)
        distances.sort(key=lambda x: x[0])
        
        # 3. Lấy K hàng xóm gần nhất
        k_nearest = distances[:self.k]
        
        # 4. Bỏ phiếu (Voting) xem nhãn nào xuất hiện nhiều nhất
        labels = [item[1] for item in k_nearest]
        predicted_label = max(set(labels), key=labels.count)
        
        return predicted_label