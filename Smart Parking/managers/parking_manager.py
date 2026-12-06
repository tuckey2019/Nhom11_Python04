from datetime import datetime
import csv
from models.parking_slot import ParkingSlot
from utils.json_handler import JSONHandler
from utils.security import SecurityManager
import json
import os

class ParkingManager:
    def __init__(self):
        self.slots = {}  
        self.monthly_passes = {"29A-111.11", "99A-999.99"} # Dữ liệu vé tháng
        self.total_revenue = 0
        self.history = [] # Lưu dữ liệu đổ ra Treeview
        self._initialize_slots()
        self.load_state()

    def _initialize_slots(self):
        for floor_idx, prefix in enumerate(['A', 'B', 'C']):
            for i in range(1, 21):
                slot_id = f"{prefix}{i:02d}"
                if i <= 5: slot_type = "compact" if prefix == 'A' else "vip"
                else: slot_type = "standard"
                self.slots[slot_id] = ParkingSlot(slot_id, slot_type)

    def check_in(self, vehicle, slot_id: str) -> bool:
        slot = self.slots.get(slot_id)
        if slot and slot.park_vehicle(vehicle):
            log_entry = (datetime.now().strftime('%H:%M:%S'), "VÀO BÃI", vehicle.ticket_code, vehicle.license_plate, slot_id, vehicle.__class__.__name__, "-")
            self.history.append(log_entry)
            JSONHandler.log_audit(f"Xe {vehicle.license_plate} nhập bãi -> Ô {slot_id}")
            self.save_state()
            return True
        return False

    def check_out(self, slot_id: str) -> dict:
        slot = self.slots.get(slot_id)
        if not slot or not slot.is_occupied: return None
            
        vehicle = slot.remove_vehicle()
        checkout_time = datetime.now()
        hours_parked = round((checkout_time - vehicle.entry_time).total_seconds() / 3600, 2)
        
        is_monthly = vehicle.license_plate in self.monthly_passes
        fee = 0 if is_monthly else vehicle.calculate_fee(hours_parked, slot.slot_type)
        self.total_revenue += fee
        
        log_entry = (checkout_time.strftime('%H:%M:%S'), "RỜI BÃI", vehicle.ticket_code, vehicle.license_plate, slot_id, vehicle.__class__.__name__, f"{fee:,.0f} đ")
        self.history.append(log_entry)
        
        encrypted_fee = SecurityManager.encrypt_data(str(fee))
        
        receipt = {
            "ticket_code": vehicle.ticket_code,
            "license_plate": vehicle.license_plate,
            "slot_id": slot_id,
            "entry_time": vehicle.entry_time.strftime('%Y-%m-%d %H:%M:%S'), # 👉 DÒNG NÀY ĐANG BỊ THIẾU TRONG CODE CỦA BẠN
            "checkout_time": checkout_time.strftime('%Y-%m-%d %H:%M:%S'),
            "parked_hours": hours_parked,
            "fee_raw": fee,
            "fee_encrypted": encrypted_fee,
            "is_monthly": is_monthly
        }
        
        # --- ĐOẠN MỚI THÊM: GHI LỊCH SỬ TÀI CHÍNH VÀO FILE JSON ---

        records = []
        if os.path.exists("financial_records.json"):
            with open("financial_records.json", "r", encoding="utf-8") as f:
                try: records = json.load(f)
                except: pass
        records.append(receipt)
        with open("financial_records.json", "w", encoding="utf-8") as f:
            json.dump(records, f, indent=4)
        # ----------------------------------------------------------

        JSONHandler.log_audit(f"Xe {vehicle.license_plate} rời bãi. Thu: {fee} VNĐ")
        self.save_state()
        return receipt

    def auto_allocate_slot(self, vehicle) -> str:
        if vehicle.__class__.__name__ == "MiniCar":
            for sid, s in self.slots.items():
                if s.slot_type == "compact" and not s.is_occupied: return sid
        for sid, s in self.slots.items():
            if s.slot_type == "standard" and not s.is_occupied: return sid
        for sid, s in self.slots.items():
            if s.slot_type == "vip" and not s.is_occupied: return sid
        for sid, s in self.slots.items():
            if not s.is_occupied: return sid
        return None

    def search_vehicle(self, plate: str) -> str:
        """Tìm vị trí đỗ của xe thất lạc"""
        for sid, s in self.slots.items():
            if s.is_occupied and s.current_vehicle.license_plate == plate:
                return sid
        return None
        
    def export_shift_report(self, file_path, shift_name):
        """Xuất báo cáo CSV bao gồm cả Doanh thu và Tồn bãi (CÓ PHÂN LOẠI VÉ THÁNG)"""
        
        # Lấy ngày hôm nay (Ví dụ: 2026-09-11)
        today_str = datetime.now().strftime('%Y-%m-%d')
        
        # 1. ĐỌC SỔ THU TIỀN (Xe đã check-out)
        records = []
        if os.path.exists("financial_records.json"):
            with open("financial_records.json", "r", encoding="utf-8") as f:
                try: 
                    all_records = json.load(f)
                    records = [rec for rec in all_records if rec.get('checkout_time', '').startswith(today_str)]
                except: pass
                
        # 2. ĐỌC TRẠNG THÁI TỒN BÃI (Xe đang check-in nhưng chưa ra)
        parked_cars = []
        for sid, slot in self.slots.items():
            if slot.is_occupied:
                v = slot.current_vehicle
                parked_cars.append({
                    "slot_id": sid,
                    "license_plate": v.license_plate,
                    "ticket_code": v.ticket_code,
                    "entry_time": v.entry_time.strftime('%Y-%m-%d %H:%M:%S'),
                    "vehicle_type": v.__class__.__name__
                })
                
        # 3. XUẤT FILE CSV VỚI 2 PHẦN TÁCH BIỆT
        with open(file_path, "w", newline='', encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            
            # --- PHẦN 1: BÁO CÁO DOANH THU HÔM NAY ---
            writer.writerow([f"=== BÁO CÁO CA TRỰC: {shift_name} ({today_str}) ==="])
            writer.writerow([])
            writer.writerow(["[1]. DANH SÁCH GIAO DỊCH ĐÃ THANH TOÁN (RỜI BÃI TRONG NGÀY)"])
            # Thêm cột Loại Vé
            writer.writerow(["Mã Vé", "Biển Số", "Vị Trí", "Giờ Vào", "Giờ Ra", "Thời Gian Đỗ (Giờ)", "Loại Vé", "Doanh Thu (VNĐ)"])
            
            total_shift_revenue = 0
            for rec in records:
                fee = rec.get('fee_raw', 0)
                total_shift_revenue += fee
                
                # Xác định loại vé từ dữ liệu JSON
                ticket_type = "Vé Tháng" if rec.get('is_monthly') else "Vé Lượt"
                
                writer.writerow([
                    rec.get('ticket_code', 'N/A'),
                    rec.get('license_plate', 'N/A'),
                    rec.get('slot_id', 'N/A'),
                    rec.get('entry_time', 'Chưa xác định'),
                    rec.get('checkout_time', 'N/A'),
                    rec.get('parked_hours', 0),
                    ticket_type,
                    fee
                ])
            # Lùi thêm 1 cột trống để khớp với vị trí cột Doanh Thu
            writer.writerow(["", "", "", "", "", "", "TỔNG THU TRONG NGÀY:", f"{total_shift_revenue:,.0f} VNĐ"])
            
            writer.writerow([])
            writer.writerow([])
            
            # --- PHẦN 2: BÁO CÁO TỒN BÃI ---
            writer.writerow(["[2]. DANH SÁCH XE ĐANG TỒN BÃI (CHƯA THANH TOÁN)"])
            # Thêm cột Loại Vé
            writer.writerow(["Mã Vé", "Biển Số", "Vị Trí", "Giờ Vào Bãi", "Loại Xe", "Loại Vé", "Trạng Thái"])
            
            for car in parked_cars:
                # Quét trực tiếp xem biển số này có nằm trong danh sách vé tháng của RAM không
                ticket_type = "Vé Tháng" if car['license_plate'] in self.monthly_passes else "Vé Lượt"
                
                writer.writerow([
                    car['ticket_code'],
                    car['license_plate'],
                    car['slot_id'],
                    car['entry_time'],
                    car['vehicle_type'],
                    ticket_type,
                    "Đang đỗ (Chờ thanh toán)"
                ])
            # Lùi thêm 1 cột trống
            writer.writerow(["", "", "", "", "", "TỔNG SỐ XE TỒN:", f"{len(parked_cars)} xe"])
    
    def save_state(self):
        """Lưu trạng thái bãi đỗ xe hiện tại xuống file JSON"""
        import json
        data = {}
        for sid, slot in self.slots.items():
            if slot.is_occupied:
                v = slot.current_vehicle
                data[sid] = {
                    "is_occupied": True,
                    "vehicle": {
                        "license_plate": v.license_plate,
                        "vehicle_type": v.__class__.__name__,
                        "ticket_code": v.ticket_code,
                        "entry_time": v.entry_time.strftime('%Y-%m-%d %H:%M:%S')
                    }
                }
            else:
                data[sid] = {"is_occupied": False}
                
        with open("slots_state.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)

    def load_state(self):
        """Đọc và phục hồi trạng thái bãi đỗ xe"""
        import json
        import os
        from models.vehicle import MiniCar, StandardCar, LargeCar, Motorbike
        from datetime import datetime

        if not os.path.exists("slots_state.json"): return

        with open("slots_state.json", "r", encoding="utf-8") as f:
            try: data = json.load(f)
            except: return

        for slot_id, info in data.items():
            if slot_id in self.slots and info.get("is_occupied"):
                v_data = info.get("vehicle", {})
                
                # Quét 2 trường hợp tên key để tránh bị UNKNOWN
                plate = v_data.get("license_plate", v_data.get("plate", "UNKNOWN"))
                v_type = v_data.get("vehicle_type", v_data.get("type", "StandardCar"))
                
                if v_type == "MiniCar": v = MiniCar(plate)
                elif v_type == "StandardCar": v = StandardCar(plate)
                elif v_type == "LargeCar": v = LargeCar(plate)
                else: v = Motorbike(plate)
                
                v.ticket_code = v_data.get("ticket_code", v.ticket_code)
                try:
                    v.entry_time = datetime.strptime(v_data.get("entry_time"), '%Y-%m-%d %H:%M:%S')
                except: pass
                
                self.slots[slot_id].current_vehicle = v
                self.slots[slot_id].is_occupied = True