from datetime import datetime, timedelta
import csv
import json
import os
import random
import re
from models.parking_slot import ParkingSlot, ParkingZone, OutdoorYard, MultiStoryFloor, BasementLevel
from utils.json_handler import JSONHandler
from utils.security import SecurityManager
try:
    from config import WEATHER_DISCOUNT_PERCENT, WEATHER_INCIDENTAL_DISCOUNT_PERCENT
except Exception:
    WEATHER_DISCOUNT_PERCENT = 0.30
    WEATHER_INCIDENTAL_DISCOUNT_PERCENT = 0.20

VTYPE_DISPLAY_MAP = {
    "Motorbike": "Xe máy",
    "MiniCar": "Ô tô nhỏ",
    "StandardCar": "Ô tô tiêu chuẩn",
    "LargeCar": "Ô tô cỡ lớn",
    "LuxuryCar": "Xe sang VIP"
}

class ParkingManager:
    def __init__(self):
        # 3 Danh muc lon: Ngoai San (San Xe May, San O To), Nha Tang (Tang 1..5 Xe May), Tang Ham (Ham O To B1..B3)
        self.categories = {
            "Ngoai San": ["San Xe May", "San O To"],
            "Nha Tang": ["Tang 1 (Xe May)", "Tang 2 (Xe May)", "Tang 3 (Xe May)", "Tang 4 (Xe May)", "Tang 5 (Xe May)"],
            "Tang Ham": ["Ham O To B1", "Ham O To B2", "Ham O To B3"]
        }
        self.zones = {}           # Ten khu vuc -> Doi tuong ParkingZone
        self.slots = {}           # slot_id (vd "SA_01") -> Doi tuong ParkingSlot
        self.slot_to_location = {}# slot_id -> (category, zone_name)
        self.monthly_passes = {}  # Bien so -> Thong tin ve thang (co thoi han 30 ngay)
        self.total_revenue = 0
        self.history = []         # Luu du lieu do ra Treeview
        self.DEFAULT_ARRIVAL_SECONDS = 6.0
        self.sensor_queue = []    # Hang cho cam bien thoi gian thuc khi xe di chuyen vao bai
        self.sensor_stats = {"total": 0, "ok": 0, "wrong_slot": 0, "wrong_zone": 0, "resolved": 0}
        
        self._initialize_slots()
        self.load_monthly_passes()
        self.load_state()

    def _initialize_slots(self):
        """Khoi tao toan bo 10 phan khu gom 200 o do (120 Xe May : 80 O To)"""
        # 1. NGOAI SAN:
        # San Xe May (SA_01..SA_20): 10 o Tiet kiem (3k/h) + 10 o Tieu chuan (5k/h)
        yard_bike = OutdoorYard("San Xe May", "SA", 20)
        self.zones["San Xe May"] = yard_bike
        cat_outdoor = "Ngoai San"
        for i in range(1, 21):
            sid = f"SA_{i:02d}"
            stype = "motorbike_eco" if i <= 10 else "motorbike_std"
            slot = ParkingSlot(sid, stype, category=cat_outdoor, zone_name="San Xe May")
            yard_bike.add_slot(slot)
            self.slots[sid] = slot
            self.slot_to_location[sid] = (cat_outdoor, "San Xe May")

        # San O To (SB_01..SB_20): 5 o nho, 10 o chuan, 5 o lon/xe tai
        yard_car = OutdoorYard("San O To", "SB", 20)
        self.zones["San O To"] = yard_car
        for i in range(1, 21):
            sid = f"SB_{i:02d}"
            if i <= 5: stype = "compact"
            elif i > 15: stype = "large"
            else: stype = "standard"
            slot = ParkingSlot(sid, stype, category=cat_outdoor, zone_name="San O To")
            yard_car.add_slot(slot)
            self.slots[sid] = slot
            self.slot_to_location[sid] = (cat_outdoor, "San O To")

        # 2. NHA TANG: Tang 1..5 danh tron cho XE MAY (Tong 100 o: 50 Tiet kiem + 50 Tieu chuan)
        cat_indoor = "Nha Tang"
        for fl_idx in range(1, 6):
            zname = f"Tang {fl_idx} (Xe May)"
            prefix = f"T{fl_idx}"
            floor_obj = MultiStoryFloor(zname, prefix, floor_number=fl_idx, total_slots=20)
            self.zones[zname] = floor_obj
            for i in range(1, 21):
                sid = f"{prefix}_{i:02d}"
                stype = "motorbike_eco" if i <= 10 else "motorbike_std"
                slot = ParkingSlot(sid, stype, category=cat_indoor, zone_name=zname)
                floor_obj.add_slot(slot)
                self.slots[sid] = slot
                self.slot_to_location[sid] = (cat_indoor, zname)

        # 3. TANG HAM: Ham B1, B2, B3 danh tron cho O TO (Tong 60 o: B1 co 5 o VIP)
        cat_basement = "Tang Ham"
        for bs_idx in range(1, 4):
            zname = f"Ham O To B{bs_idx}"
            prefix = f"B{bs_idx}"
            bs_obj = BasementLevel(zname, prefix, basement_level=bs_idx, total_slots=20)
            self.zones[zname] = bs_obj
            for i in range(1, 21):
                sid = f"{prefix}_{i:02d}"
                if bs_idx == 1 and i <= 5:
                    stype = "vip"
                elif i <= 5:
                    stype = "compact"
                else:
                    stype = "standard"
                slot = ParkingSlot(sid, stype, category=cat_basement, zone_name=zname)
                bs_obj.add_slot(slot)
                self.slots[sid] = slot
                self.slot_to_location[sid] = (cat_basement, zname)

        # Alias tuong thich nguoc cho cac ma cu A01..C20
        for i in range(1, 21):
            self.slots[f"A{i:02d}"] = self.slots[f"SA_{i:02d}"]
            self.slots[f"B{i:02d}"] = self.slots[f"T1_{i:02d}"]
            self.slots[f"C{i:02d}"] = self.slots[f"B1_{i:02d}"]

    # ================= QUAN LY VE THANG (CO THOI HAN 30 NGAY) =================

    def load_monthly_passes(self):
        """Doc danh sach ve thang tu file monthly_passes.json"""
        self.monthly_passes = {}
        pass_file = "monthly_passes.json"
        if os.path.exists(pass_file):
            try:
                with open(pass_file, "r", encoding="utf-8") as f:
                    self.monthly_passes = json.load(f)
            except Exception:
                self.monthly_passes = {}

        if not self.monthly_passes:
            today = datetime.now()
            exp_date = (today + timedelta(days=30)).strftime("%Y-%m-%d")
            self.monthly_passes = {
                "29A-111.11": {
                    "license_plate": "29A-111.11",
                    "vehicle_type": "StandardCar",
                    "owner_name": "Nguyen Van A",
                    "phone": "0912345678",
                    "registered_date": today.strftime("%Y-%m-%d"),
                    "expiry_date": exp_date
                },
                "59P1-123.45": {
                    "license_plate": "59P1-123.45",
                    "vehicle_type": "Motorbike",
                    "owner_name": "Tran Van B",
                    "phone": "0987654321",
                    "registered_date": today.strftime("%Y-%m-%d"),
                    "expiry_date": exp_date
                }
            }
            self.save_monthly_passes()

    def save_monthly_passes(self):
        """Luu danh sach ve thang xuong file JSON"""
        with open("monthly_passes.json", "w", encoding="utf-8") as f:
            json.dump(self.monthly_passes, f, indent=4, ensure_ascii=False)

    def register_monthly_pass(self, plate: str, vehicle_type="Motorbike", owner_name="Khách hàng", phone="0900000000", days=30):
        """Dang ky ve thang moi co thoi han"""
        clean_p = plate.strip().upper()
        today = datetime.now()
        exp_date = (today + timedelta(days=days)).strftime("%Y-%m-%d")
        self.monthly_passes[clean_p] = {
            "license_plate": clean_p,
            "vehicle_type": vehicle_type,
            "owner_name": owner_name,
            "phone": phone,
            "registered_date": today.strftime("%Y-%m-%d"),
            "expiry_date": exp_date
        }
        self.save_monthly_passes()
        JSONHandler.log_audit(f"Đăng ký vé tháng cho xe {clean_p} (Hạn đến: {exp_date})")
        return exp_date

    def renew_monthly_pass(self, plate: str, days=30) -> tuple:
        """Gia han ve thang them so ngay (mac dinh 30 ngay)"""
        clean_p = plate.strip().upper()
        if clean_p not in self.monthly_passes:
            return False, "Xe chưa từng đăng ký vé tháng!"
        
        info = self.monthly_passes[clean_p]
        today = datetime.now().date()
        try:
            curr_exp = datetime.strptime(info.get("expiry_date", ""), "%Y-%m-%d").date()
        except Exception:
            curr_exp = today

        base_date = curr_exp if curr_exp > today else today
        new_exp = base_date + timedelta(days=days)
        info["expiry_date"] = new_exp.strftime("%Y-%m-%d")
        self.save_monthly_passes()
        JSONHandler.log_audit(f"Gia hạn vé tháng cho xe {clean_p} thêm {days} ngày (Hạn mới: {info['expiry_date']})")
        return True, info["expiry_date"]

    def check_monthly_status(self, plate: str) -> tuple:
        """Kiem tra xe co ve thang con han hay khong. Tra ve (is_valid, remaining_days, status_text)"""
        clean_p = plate.strip().upper()
        if clean_p not in self.monthly_passes:
            return False, 0, "Vé lượt"
        
        info = self.monthly_passes[clean_p]
        exp_str = info.get("expiry_date", "")
        today = datetime.now().date()
        try:
            exp_date = datetime.strptime(exp_str, "%Y-%m-%d").date()
            diff_days = (exp_date - today).days
            if diff_days >= 0:
                return True, diff_days, f"Còn {diff_days} ngày"
            else:
                return False, diff_days, f"Hết hạn {-diff_days} ngày"
        except Exception:
            return False, 0, "Lỗi định dạng hạn vé"

    # ================= DINH DANG & TIEN ICH O DO =================

    @staticmethod
    def generate_ticket_signature(ticket_code: str, plate: str, entry_time: str) -> str:
        """Tao chu ky so HMAC-SHA256 xac thuc ve xe chong gian lan"""
        import hmac, hashlib
        key = b"SMART_PARKING_HMAC_SECRET_2026"
        msg = f"{ticket_code}|{plate}|{entry_time}".encode('utf-8')
        return hmac.new(key, msg, hashlib.sha256).hexdigest()[:8].upper()

    def get_active_vehicles(self) -> list:
        """Tra ve danh sach tat ca cac xe dang do trong bai: [{slot_id, plate, ticket, type, dims, ...}]"""
        active = []
        for sid, slot in self.slots.items():
            if sid == slot.slot_id and slot.is_occupied and slot.current_vehicle:
                v = slot.current_vehicle
                cat, subz = self.get_slot_location(sid)
                l = getattr(v, 'length', 0)
                w = getattr(v, 'width', 0)
                dims = f"{l} x {w} mm" if l > 0 and w > 0 else "Tiêu chuẩn"
                vtype_name = getattr(v, '__class__', None).__name__ if v else "StandardCar"
                vtype_disp = VTYPE_DISPLAY_MAP.get(vtype_name, vtype_name)
                active.append({
                    "slot_id": sid,
                    "license_plate": v.license_plate,
                    "ticket_code": v.ticket_code,
                    "vehicle_type": v.__class__.__name__,
                    "category": cat,
                    "zone_name": subz,
                    "slot_type": slot.slot_type,
                    "dimensions": dims,
                    "entry_time": v.entry_time.strftime('%Y-%m-%d %H:%M:%S'),
                    "display_text": f"{v.license_plate}  |  Ô {sid}  |  {v.ticket_code}  |  {vtype_disp}"
                })
        active.sort(key=lambda x: x["license_plate"])
        return active

    def normalize_slot_id(self, sid: str) -> str:
        """Chuan hoa ma o do: SA01 -> SA_01, T101 -> T1_01, B101 -> B1_01"""
        if not sid:
            return ""
        sid = sid.strip().upper()
        if sid in self.slots:
            return sid
        m = re.match(r"^([A-Z0-9]{2})(\d{2})$", sid)
        if m:
            candidate = f"{m.group(1)}_{m.group(2)}"
            if candidate in self.slots:
                return candidate
        old_map = {'A': 'SA_', 'B': 'T1_', 'C': 'B1_'}
        if len(sid) >= 3 and sid[0] in old_map and sid[1:].isdigit():
            candidate = f"{old_map[sid[0]]}{int(sid[1:]):02d}"
            if candidate in self.slots:
                return candidate
        return sid

    def get_slot_location(self, slot_id: str):
        """Tra ve tuple (category, zone_name) cho mot slot_id"""
        norm_id = self.normalize_slot_id(slot_id)
        if norm_id in self.slot_to_location:
            return self.slot_to_location[norm_id]
        return ("Ngoai San", "San Xe May")

    def _upsert_history_status(self, ticket_code: str, action: str, slot_text: str, plate: str, vtype_disp: str, fee_str: str = "-"):
        """Cap nhat hoac dua dong trang thai moi nhat cua ve len dau bang lich su Treeview"""
        pending_prefixes = ("ĐANG VÀO", "ĐỖ SAI", "SAI BÃI")
        self.history = [
            row for row in self.history
            if not (len(row) >= 3 and row[2] == ticket_code and any(str(row[1]).startswith(p) for p in pending_prefixes))
        ]
        self.history.append((
            datetime.now().strftime('%H:%M:%S'),
            action,
            ticket_code,
            plate,
            slot_text,
            vtype_disp,
            fee_str
        ))

    def get_pending_sensor_reservation(self, slot_id: str, exclude_ticket: str = None):
        """Tra ve ban ghi sensor_queue dang giu cho thuc te tai slot_id (neu co)"""
        norm_id = self.normalize_slot_id(slot_id)
        for item in self.sensor_queue:
            if exclude_ticket and item.get("ticket_code") == exclude_ticket:
                continue
            if item.get("status") in ("WRONG_SLOT", "WRONG_ZONE") and item.get("actual_slot") == norm_id:
                return item
        return None

    def is_slot_unavailable(self, slot_id: str, exclude_ticket: str = None) -> bool:
        """
        Khoa kep: O khong kha dung neu:
        1. O dang co xe (ke ca xe DANG VAO bai hoac xe da do), HOAC
        2. Cam bien da phat hien 1 xe do nham vao o nay va dang cho nhan vien xac nhan cap nhat.
        """
        norm_id = self.normalize_slot_id(slot_id)
        slot = self.slots.get(norm_id)
        if not slot or slot.is_occupied:
            return True
        if self.get_pending_sensor_reservation(norm_id, exclude_ticket=exclude_ticket) is not None:
            return True
        return False

    def check_in(self, vehicle, slot_id: str, queue_mode: bool = True, source_label: str = "Xếp tự động (AI)", wait_seconds: float = None) -> bool:
        norm_id = self.normalize_slot_id(slot_id)
        slot = self.slots.get(norm_id)
        if slot and slot.park_vehicle(vehicle):
            cat, subz = self.get_slot_location(norm_id)
            vehicle.expected_slot = norm_id
            if queue_mode:
                vehicle.parking_status = "IN_TRANSIT"
                vehicle.parking_status_note = f"Đang di chuyển tới {norm_id}"
            else:
                vehicle.parking_status = "OK"
                vehicle.parking_status_note = ""

            # Nếu xe vào bãi đỗ Ngoài Sân khi thời tiết lúc vào đang xấu (Trời mưa / bão)
            if cat == "Ngoai San" and not getattr(vehicle, 'is_weather_discounted', False):
                try:
                    from utils.extensions import WeatherManager
                    w_curr = WeatherManager.get_weather_status()
                    if w_curr.get("is_bad_weather", False):
                        vehicle.is_weather_discounted = True
                        cond_name = w_curr.get("condition", "Trời mưa")
                        vehicle.discount_reason = f"Đỗ ngoài sân gặp thời tiết xấu từ lúc vào ({cond_name}) - Giảm {int(WEATHER_DISCOUNT_PERCENT * 100)}%"
                except Exception:
                    pass

            vtype_name = getattr(vehicle, '__class__', None).__name__ if vehicle else "StandardCar"
            vtype_disp = VTYPE_DISPLAY_MAP.get(vtype_name, vtype_name)
            now_str = datetime.now().strftime('%H:%M:%S')

            if queue_mode:
                wait_s = float(wait_seconds) if wait_seconds is not None else self.DEFAULT_ARRIVAL_SECONDS
                self._upsert_history_status(vehicle.ticket_code, "ĐANG VÀO BÃI...", norm_id, vehicle.license_plate, vtype_disp, "-")
                self.sensor_queue.insert(0, {
                    "ticket_code": vehicle.ticket_code,
                    "license_plate": vehicle.license_plate,
                    "vehicle_type": vtype_name,
                    "vehicle_type_disp": vtype_disp,
                    "source_label": source_label,
                    "entry_time_str": now_str,
                    "assigned_slot": norm_id,
                    "assigned_cat": cat,
                    "assigned_subzone": subz,
                    "actual_slot": None,
                    "actual_cat": "",
                    "actual_subzone": "",
                    "status": "IN_TRANSIT",
                    "reason": f"Xe đang di chuyển tới ô {norm_id}...",
                    "remaining_sec": wait_s,
                    "total_sec": wait_s,
                    "conflict_with_plate": None,
                    "counted": False,
                })
                self.sensor_queue = self.sensor_queue[:200]
            else:
                log_entry = (now_str, "VÀO BÃI", vehicle.ticket_code, vehicle.license_plate, norm_id, vtype_disp, "-")
                self.history.append(log_entry)

            JSONHandler.log_audit(f"Xe {vehicle.license_plate} vào bãi ({source_label}) -> Ô {norm_id} ({cat} - {subz})")
            self.save_state()
            return True
        return False

    def preview_checkout(self, query: str) -> dict:
        """Xem truoc chi tiet hoa don"""
        if not query:
            return None
        q = query.strip().upper()
        if "|" in q:
            parts = [p.strip() for p in q.split("|")]
            q = parts[0]

        norm_id = self.normalize_slot_id(q)
        slot = self.slots.get(norm_id)
        if not slot or not slot.is_occupied:
            found_sid = self.search_vehicle(q)
            if found_sid:
                norm_id = found_sid
                slot = self.slots.get(norm_id)
            else:
                return None

        if not slot or not slot.is_occupied:
            return None

        vehicle = slot.current_vehicle
        checkout_time = datetime.now()
        hours_parked = round((checkout_time - vehicle.entry_time).total_seconds() / 3600, 2)
        if hours_parked == 0:
            hours_parked = 0.5

        is_valid_monthly, days_left, month_msg = self.check_monthly_status(vehicle.license_plate)
        is_monthly = is_valid_monthly
        fee = 0 if is_monthly else vehicle.calculate_fee(hours_parked, slot.slot_type)

        cat, subz = self.get_slot_location(norm_id)
        is_outdoor = (cat == "Ngoai San")

        try:
            from utils.extensions import WeatherManager
            curr_w = WeatherManager.get_weather_status()
            is_bad_now = curr_w.get("is_bad_weather", False)
            cond_desc = curr_w.get("condition", "Trời mưa")
        except Exception:
            is_bad_now = False
            cond_desc = "Trời mưa"

        # Phân tách 2 chính sách ưu đãi thời tiết rõ ràng:
        # 1. Bồi thường điều phối (Giảm 30%): Lúc vào trời đã mưa/xấu nhưng hết chỗ trong nhà (buộc đỗ ngoài sân)
        # 2. Hỗ trợ rủi ro phát sinh (Giảm 20%): Lúc vào trời đẹp, nhưng trong lúc đỗ phát sinh thời tiết xấu ngoài sân
        is_forced_weather = getattr(vehicle, 'is_weather_discounted', False)
        is_incidental_weather = (is_outdoor and is_bad_now and not is_forced_weather)

        discount_applied = False
        discount_amount = 0
        discount_reason = getattr(vehicle, 'discount_reason', '')
        if is_monthly:
            discount_reason = f"Vé tháng hợp lệ ({month_msg})"
        elif is_forced_weather and fee > 0:
            discount_applied = True
            discount_amount = round(fee * WEATHER_DISCOUNT_PERCENT)
            fee = max(0, fee - discount_amount)
            if not discount_reason:
                discount_reason = f"Thời tiết xấu hết chỗ trong nhà - Giảm {int(WEATHER_DISCOUNT_PERCENT * 100)}%"
        elif is_incidental_weather and fee > 0:
            discount_applied = True
            discount_amount = round(fee * WEATHER_INCIDENTAL_DISCOUNT_PERCENT)
            fee = max(0, fee - discount_amount)
            discount_reason = f"Hỗ trợ thời tiết xấu phát sinh ngoài sân ({cond_desc}) - Giảm {int(WEATHER_INCIDENTAL_DISCOUNT_PERCENT * 100)}%"

        sig = self.generate_ticket_signature(vehicle.ticket_code, vehicle.license_plate, vehicle.entry_time.strftime('%Y-%m-%d %H:%M:%S'))
        l = getattr(vehicle, 'length', 0)
        w = getattr(vehicle, 'width', 0)
        dims = f"{l} x {w} mm" if l > 0 and w > 0 else "Tiêu chuẩn"

        return {
            "ticket_code": vehicle.ticket_code,
            "license_plate": vehicle.license_plate,
            "slot_id": norm_id,
            "category": cat,
            "zone_name": subz,
            "slot_type": slot.slot_type,
            "vehicle_type": vehicle.__class__.__name__,
            "dimensions": dims,
            "hmac_signature": f"VERIFIED [{sig}]",
            "entry_time": vehicle.entry_time.strftime('%Y-%m-%d %H:%M:%S'),
            "checkout_time": checkout_time.strftime('%Y-%m-%d %H:%M:%S'),
            "parked_hours": hours_parked,
            "fee_raw": fee,
            "is_monthly": is_monthly,
            "monthly_expired": (not is_valid_monthly and vehicle.license_plate in self.monthly_passes),
            "discount_applied": discount_applied,
            "discount_amount": discount_amount,
            "discount_reason": discount_reason
        }

    def check_out(self, slot_id: str) -> dict:
        norm_id = self.normalize_slot_id(slot_id)
        slot = self.slots.get(norm_id)
        if not slot or not slot.is_occupied:
            found_sid = self.search_vehicle(slot_id)
            if found_sid:
                norm_id = found_sid
                slot = self.slots.get(norm_id)
            else:
                return None
            
        vehicle = slot.remove_vehicle()
        checkout_time = datetime.now()
        hours_parked = round((checkout_time - vehicle.entry_time).total_seconds() / 3600, 2)
        if hours_parked == 0:
            hours_parked = 0.5
        
        is_valid_monthly, days_left, month_msg = self.check_monthly_status(vehicle.license_plate)
        is_monthly = is_valid_monthly
        fee = 0 if is_monthly else vehicle.calculate_fee(hours_parked, slot.slot_type)
        
        cat, subz = self.get_slot_location(norm_id)
        is_outdoor = (cat == "Ngoai San")

        try:
            from utils.extensions import WeatherManager
            curr_w = WeatherManager.get_weather_status()
            is_bad_now = curr_w.get("is_bad_weather", False)
            cond_desc = curr_w.get("condition", "Trời mưa")
        except Exception:
            is_bad_now = False
            cond_desc = "Trời mưa"

        is_forced_weather = getattr(vehicle, 'is_weather_discounted', False)
        is_incidental_weather = (is_outdoor and is_bad_now and not is_forced_weather)

        discount_applied = False
        discount_amount = 0
        discount_reason = getattr(vehicle, 'discount_reason', '')
        if is_monthly:
            discount_reason = f"Vé tháng hợp lệ ({month_msg})"
        elif is_forced_weather and fee > 0:
            discount_applied = True
            discount_amount = round(fee * WEATHER_DISCOUNT_PERCENT)
            fee = max(0, fee - discount_amount)
            if not discount_reason:
                discount_reason = f"Thời tiết xấu hết chỗ trong nhà - Giảm {int(WEATHER_DISCOUNT_PERCENT * 100)}%"
        elif is_incidental_weather and fee > 0:
            discount_applied = True
            discount_amount = round(fee * WEATHER_INCIDENTAL_DISCOUNT_PERCENT)
            fee = max(0, fee - discount_amount)
            discount_reason = f"Hỗ trợ thời tiết xấu phát sinh ngoài sân ({cond_desc}) - Giảm {int(WEATHER_INCIDENTAL_DISCOUNT_PERCENT * 100)}%"

        self.total_revenue += fee
        
        vtype_name = getattr(vehicle, '__class__', None).__name__ if vehicle else "StandardCar"
        vtype_disp = VTYPE_DISPLAY_MAP.get(vtype_name, vtype_name)
        log_entry = (checkout_time.strftime('%H:%M:%S'), "RỜI BÃI", vehicle.ticket_code, vehicle.license_plate, norm_id, vtype_disp, f"{fee:,.0f} đ")
        self.history.append(log_entry)
        
        encrypted_fee = SecurityManager.encrypt_data(str(fee))
        cat, subz = self.get_slot_location(norm_id)
        
        receipt = {
            "ticket_code": vehicle.ticket_code,
            "license_plate": vehicle.license_plate,
            "slot_id": norm_id,
            "category": cat,
            "zone_name": subz,
            "entry_time": vehicle.entry_time.strftime('%Y-%m-%d %H:%M:%S'),
            "checkout_time": checkout_time.strftime('%Y-%m-%d %H:%M:%S'),
            "parked_hours": hours_parked,
            "fee_raw": fee,
            "fee_encrypted": encrypted_fee,
            "is_monthly": is_monthly,
            "discount_applied": discount_applied,
            "discount_amount": discount_amount,
            "discount_reason": discount_reason
        }
        
        # Ghi lich su tai chinh
        records = []
        if os.path.exists("financial_records.json"):
            with open("financial_records.json", "r", encoding="utf-8") as f:
                try: records = json.load(f)
                except Exception: pass
        records.append(receipt)
        with open("financial_records.json", "w", encoding="utf-8") as f:
            json.dump(records, f, indent=4, ensure_ascii=False)

        JSONHandler.log_audit(f"Xe {vehicle.license_plate} rời bãi từ ô {norm_id}. Thu: {fee:,.0f} VNĐ (Giảm giá: {discount_amount:,.0f} VNĐ)")
        for item in self.sensor_queue:
            if item.get("ticket_code") == vehicle.ticket_code and item.get("status") in ("IN_TRANSIT", "WRONG_SLOT", "WRONG_ZONE", "OK", "RESOLVED"):
                item["status"] = "EXITED"
                item["remaining_sec"] = 0.0
                item["reason"] = f"Xe đã xuất bãi từ ô {norm_id}"
        self.save_state()
        return receipt

    # ================= THUAT TOAN AI PHAN LUONG CHUYEN BIET =================

    def auto_allocate_slot(self, vehicle, preferred_subzone=None, is_bad_weather=False, is_vip=False) -> str:
        """
        Thuat toan AI phan luong nghiem ngat:
        - Xe may: TUYET DOI chi vao San Xe May hoac Nha Tang (Tang 1..5). Uu tien Tiet kiem (3k) truoc, Tieu chuan (5k) sau.
                  Khi mua/nang gat: Uu tien Nha Tang co mai che.
        - O to: TUYET DOI chi vao Ham O To (B1..B3) hoac San O To (SB).
                Neu yeu cau VIP: Uu tien o VIP Ham B1.
                Khi mua/nang gat: Uu tien Tang Ham tranh mua.
        """
        v_type = vehicle.__class__.__name__
        if v_type == "LuxuryCar" or getattr(vehicle, "is_vip_request", False):
            is_vip = True

        # ---------------- 1. XE MAY (MOTORBIKE) ----------------
        if v_type == "Motorbike":
            bike_indoor = ["Tang 1 (Xe May)", "Tang 2 (Xe May)", "Tang 3 (Xe May)", "Tang 4 (Xe May)", "Tang 5 (Xe May)"]
            bike_outdoor = ["San Xe May"]

            # Khi thoi tiet xau (mua / nang gat) -> Uu tien cao nhat vao Nha Tang co mai che
            if is_bad_weather:
                if preferred_subzone and preferred_subzone in bike_indoor:
                    zone = self.zones[preferred_subzone]
                    for sid, s in zone.slots.items():
                        if s.slot_type == "motorbike_eco" and not self.is_slot_unavailable(sid): return sid
                    for sid, s in zone.slots.items():
                        if not self.is_slot_unavailable(sid): return sid

                for zname in bike_indoor:
                    zone = self.zones[zname]
                    for sid, s in zone.slots.items():
                        if s.slot_type == "motorbike_eco" and not self.is_slot_unavailable(sid): return sid
                for zname in bike_indoor:
                    zone = self.zones[zname]
                    for sid, s in zone.slots.items():
                        if not self.is_slot_unavailable(sid): return sid

                # Nha tang da day -> Cho ra San Xe May va giam gia 30%
                yard = self.zones["San Xe May"]
                for sid, s in yard.slots.items():
                    if not self.is_slot_unavailable(sid):
                        vehicle.is_weather_discounted = True
                        vehicle.discount_reason = f"Thời tiết xấu hết chỗ trong nhà (Giảm {int(WEATHER_DISCOUNT_PERCENT * 100)}%)"
                        return sid
                return None

            # Thoi tiet binh thuong -> Neu nhan vien dang xem 1 khu xe may
            if preferred_subzone and preferred_subzone in (bike_outdoor + bike_indoor):
                zone = self.zones[preferred_subzone]
                for sid, s in zone.slots.items():
                    if s.slot_type == "motorbike_eco" and not self.is_slot_unavailable(sid): return sid
                for sid, s in zone.slots.items():
                    if not self.is_slot_unavailable(sid): return sid

            # Quet toan bo khu xe may: San Xe May -> Nha Tang (Uu tien Tiet kiem truoc)
            all_bike_zones = bike_outdoor + bike_indoor
            for zname in all_bike_zones:
                zone = self.zones[zname]
                for sid, s in zone.slots.items():
                    if s.slot_type == "motorbike_eco" and not self.is_slot_unavailable(sid): return sid
            for zname in all_bike_zones:
                zone = self.zones[zname]
                for sid, s in zone.slots.items():
                    if not self.is_slot_unavailable(sid): return sid
            return None

        # ---------------- 2. O TO (CAR: MINICAR, STANDARDCAR, LARGECAR) ----------------
        else:
            car_indoor = ["Ham O To B1", "Ham O To B2", "Ham O To B3"]
            car_outdoor = ["San O To"]

            # 2.1 Neu khach yeu cau o VIP hoac la xe sang VIP -> Chi xep vao o VIP o Ham B1
            if is_vip:
                b1_zone = self.zones["Ham O To B1"]
                for sid, s in b1_zone.slots.items():
                    if s.slot_type == "vip" and not self.is_slot_unavailable(sid):
                        return sid
                # Neu tat ca o VIP o B1 deu da kin
                return None

            # 2.2 Xe thuong (is_vip=False): TUYET DOI KHONG xep vao o VIP (chan hoan toan s.slot_type != "vip")
            # Khi thoi tiet xau (mua / nang gat) -> Uu tien Ham B1..B3 tranh mua
            if is_bad_weather:
                for zname in car_indoor:
                    zone = self.zones[zname]
                    if v_type == "MiniCar":
                        for sid, s in zone.slots.items():
                            if s.slot_type in ("compact", "standard") and not self.is_slot_unavailable(sid): return sid
                    elif v_type == "LargeCar":
                        for sid, s in zone.slots.items():
                            if s.slot_type in ("standard", "large") and not self.is_slot_unavailable(sid): return sid
                    for sid, s in zone.slots.items():
                        if not self.is_slot_unavailable(sid) and s.slot_type != "vip": return sid

                # Ham het cho -> Do San O To ngoai troi va giam gia 30%
                yard = self.zones["San O To"]
                for sid, s in yard.slots.items():
                    if not self.is_slot_unavailable(sid) and s.slot_type != "vip":
                        vehicle.is_weather_discounted = True
                        vehicle.discount_reason = f"Thời tiết xấu hết chỗ trong nhà (Giảm {int(WEATHER_DISCOUNT_PERCENT * 100)}%)"
                        return sid
                return None

            # Thoi tiet binh thuong: Uu tien phan khu o to dang xem
            if preferred_subzone and preferred_subzone in (car_indoor + car_outdoor):
                zone = self.zones[preferred_subzone]
                if v_type == "MiniCar":
                    for sid, s in zone.slots.items():
                        if s.slot_type == "compact" and not self.is_slot_unavailable(sid): return sid
                elif v_type == "LargeCar":
                    for sid, s in zone.slots.items():
                        if s.slot_type == "large" and not self.is_slot_unavailable(sid): return sid
                for sid, s in zone.slots.items():
                    if s.slot_type == "standard" and not self.is_slot_unavailable(sid): return sid
                for sid, s in zone.slots.items():
                    if not self.is_slot_unavailable(sid) and s.slot_type != "vip": return sid

            # Quet toan bo khu vuc o to (TUYET DOI loai tru o VIP khi is_vip=False)
            all_car_zones = car_indoor + car_outdoor
            if v_type == "MiniCar":
                for zname in all_car_zones:
                    for sid, s in self.zones[zname].slots.items():
                        if s.slot_type == "compact" and not self.is_slot_unavailable(sid): return sid

            elif v_type == "LargeCar":
                # Uu tien San O To cho xe lon/xe tai
                for sid, s in self.zones["San O To"].slots.items():
                    if s.slot_type == "large" and not self.is_slot_unavailable(sid): return sid
                for zname in car_indoor:
                    for sid, s in self.zones[zname].slots.items():
                        if s.slot_type == "standard" and not self.is_slot_unavailable(sid): return sid

            for zname in all_car_zones:
                for sid, s in self.zones[zname].slots.items():
                    if s.slot_type == "standard" and not self.is_slot_unavailable(sid): return sid
            for zname in all_car_zones:
                for sid, s in self.zones[zname].slots.items():
                    if not self.is_slot_unavailable(sid) and s.slot_type != "vip": return sid
            return None

    # ================= GIAM SAT CAM BIEN & DOI CHIEU VI TRI THUC TE =================

    def _find_replacement_slot(self, vehicle, preferred_subz: str, exclude_slots=None, extra_free_slot: str = None) -> str:
        """Tim o trong hop le gan nhat cho xe bi chiem cho hoac phai ne"""
        excl = set(exclude_slots or [])
        v_type = vehicle.__class__.__name__ if vehicle else "StandardCar"
        is_vip_vehicle = (v_type == "LuxuryCar" or getattr(vehicle, "is_vip_request", False))

        def is_usable(sid):
            if sid in excl:
                return False
            s = self.slots.get(sid)
            if not s:
                return False
            if v_type == "Motorbike":
                if not (sid.startswith("SA_") or sid.startswith("T")):
                    return False
            else:
                if not (sid.startswith("SB_") or sid.startswith("B")):
                    return False
                if not is_vip_vehicle and s.slot_type == "vip":
                    return False
            if sid == extra_free_slot:
                return True
            return not self.is_slot_unavailable(sid)

        # Uu tien 1: cung phan khu
        if preferred_subz in self.zones:
            for sid in self.zones[preferred_subz].slots:
                if is_usable(sid):
                    return sid
        # Uu tien 2: cung loai xe o cac phan khu khac
        for zname, zone in self.zones.items():
            for sid in zone.slots:
                if is_usable(sid):
                    return sid
        return None

    def simulate_sensor_actual_slot(self, vehicle, assigned_slot: str, mode: str = "random") -> dict:
        """
        Mo phong tin hieu cam bien tai o do bao ve khi xe di chuyen vao bai:
        - Kiem tra truoc xem o chi dinh co bi xe khac chiem cho trong luc dang vao hay khong.
        - mode='random' (mac dinh): ~50% dung o, ~25% sai o cung bai, ~15% sai bai, ~10% xung dot neu co nhieu xe dang vao.
        - mode='ok': ep dung o chi dinh (tru khi o bi chiem -> dat sang o ke ben).
        - mode='wrong_slot': ep sai o trong cung phan khu (VD: SA_01 -> SA_03).
        - mode='wrong_zone': ep sai bai / sai quy dinh (khac phan khu hoac vao nham o VIP / khu xe khac).
        - mode='conflict': ep xe do nham vao dung o S2 cua 1 xe khac dang di chuyen vao bai.
        """
        assigned_sid = self.normalize_slot_id(assigned_slot)
        assigned_slot_obj = self.slots.get(assigned_sid)
        assigned_cat, assigned_subz = self.get_slot_location(assigned_sid)
        v_type = vehicle.__class__.__name__ if vehicle else "StandardCar"
        v_ticket = getattr(vehicle, "ticket_code", None)
        is_vip_vehicle = (v_type == "LuxuryCar" or getattr(vehicle, "is_vip_request", False))

        # 0. Kiem tra o assigned_sid da bi xe khac chiem cho / dat cam bien truoc chua
        stolen_res = self.get_pending_sensor_reservation(assigned_sid, exclude_ticket=v_ticket)
        phys_occupied_by_other = (
            assigned_slot_obj is not None
            and assigned_slot_obj.is_occupied
            and assigned_slot_obj.current_vehicle is not None
            and assigned_slot_obj.current_vehicle != vehicle
        )
        if stolen_res is not None or phys_occupied_by_other:
            thief_plate = (
                stolen_res.get("license_plate")
                if stolen_res
                else assigned_slot_obj.current_vehicle.license_plate
            )
            rep_sid = self._find_replacement_slot(vehicle, assigned_subz, exclude_slots={assigned_sid})
            if rep_sid:
                rep_cat, rep_subz = self.get_slot_location(rep_sid)
                rep_obj = self.slots.get(rep_sid)
                return {
                    "assigned_slot": assigned_sid,
                    "assigned_cat": assigned_cat,
                    "assigned_subzone": assigned_subz,
                    "assigned_slot_type": assigned_slot_obj.slot_type if assigned_slot_obj else "",
                    "actual_slot": rep_sid,
                    "actual_cat": rep_cat,
                    "actual_subzone": rep_subz,
                    "actual_slot_type": rep_obj.slot_type if rep_obj else "",
                    "status": "WRONG_SLOT",
                    "is_match": False,
                    "conflict_with_plate": thief_plate,
                    "reason": f"Ô chỉ định {assigned_sid} đã bị xe {thief_plate} chiếm chỗ -> Tài xế đánh lái sang ô trống {rep_sid}.",
                }

        all_empty = [
            sid for sid, s in self.slots.items()
            if sid == s.slot_id and not self.is_slot_unavailable(sid, exclude_ticket=v_ticket) and sid != assigned_sid
        ]
        same_zone_empty = [
            sid for sid in all_empty
            if self.get_slot_location(sid)[1] == assigned_subz
            and (is_vip_vehicle or self.slots[sid].slot_type != "vip")
            and (not is_vip_vehicle or self.slots[sid].slot_type == "vip")
        ]

        # Danh sach cac xe KHAC cung dang IN_TRANSIT (de mo phong tinh huong Xe 1 chiem mat S2 cua Xe 2)
        in_transit_others = []
        for item in self.sensor_queue:
            if item.get("ticket_code") == v_ticket:
                continue
            if item.get("status") != "IN_TRANSIT":
                continue
            other_sid = item.get("assigned_slot")
            if not other_sid or other_sid == assigned_sid:
                continue
            if self.get_pending_sensor_reservation(other_sid, exclude_ticket=v_ticket):
                continue
            in_transit_others.append(item)

        # Danh sach o thuoc khu khac / sai quy dinh phu hop de minh hoa sai bai
        if v_type == "Motorbike":
            diff_same_type = [
                sid for sid in all_empty
                if (sid.startswith("SA_") or sid.startswith("T")) and self.get_slot_location(sid)[1] != assigned_subz
            ]
            cross_type = [sid for sid in all_empty if sid.startswith("SB_")]
        else:
            vip_misuse = [
                sid for sid in all_empty
                if not is_vip_vehicle and self.slots[sid].slot_type == "vip"
            ]
            diff_same_type = [
                sid for sid in all_empty
                if (sid.startswith("SB_") or sid.startswith("B"))
                and self.get_slot_location(sid)[1] != assigned_subz
                and (is_vip_vehicle or self.slots[sid].slot_type != "vip")
            ]
            cross_type = vip_misuse + [sid for sid in all_empty if sid.startswith("SA_")]

        diff_zone_candidates = diff_same_type + cross_type

        chosen_mode = (mode or "random").lower()
        if chosen_mode == "random":
            roll = random.random()
            if in_transit_others:
                if roll < 0.50:
                    chosen_mode = "ok"
                elif roll < 0.75:
                    chosen_mode = "wrong_slot"
                elif roll < 0.90:
                    chosen_mode = "wrong_zone"
                else:
                    chosen_mode = "conflict"
            else:
                if roll < 0.50:
                    chosen_mode = "ok"
                elif roll < 0.80:
                    chosen_mode = "wrong_slot"
                else:
                    chosen_mode = "wrong_zone"

        actual_sid = assigned_sid
        status = "OK"
        conflict_with_plate = None

        if chosen_mode == "conflict":
            # Uu tien xe cung loai (xe may -> xe may, o to -> o to) neu co
            same_class_targets = [
                it for it in in_transit_others
                if (v_type == "Motorbike") == (it.get("vehicle_type") == "Motorbike")
            ]
            target_item = (same_class_targets or in_transit_others)[0] if in_transit_others else None
            if target_item:
                actual_sid = target_item["assigned_slot"]
                conflict_with_plate = target_item["license_plate"]
                act_s_obj = self.slots.get(actual_sid)
                is_same_cat_ok = (v_type == "Motorbike") == (actual_sid.startswith("SA_") or actual_sid.startswith("T"))
                is_vip_violation = (act_s_obj and act_s_obj.slot_type == "vip" and not is_vip_vehicle)
                status = "WRONG_ZONE" if (not is_same_cat_ok or is_vip_violation) else "WRONG_SLOT"
            else:
                chosen_mode = "wrong_slot"

        if chosen_mode == "wrong_slot":
            if same_zone_empty:
                nearby = same_zone_empty[:5]
                actual_sid = random.choice(nearby)
                status = "WRONG_SLOT"
            elif diff_zone_candidates:
                actual_sid = random.choice(diff_zone_candidates)
                status = "WRONG_ZONE"
        elif chosen_mode == "wrong_zone":
            if diff_zone_candidates:
                if v_type != "Motorbike" and not is_vip_vehicle:
                    vip_slots = [sid for sid in all_empty if self.slots[sid].slot_type == "vip"]
                    diff_cat = [
                        sid for sid in diff_same_type
                        if self.get_slot_location(sid)[0] != assigned_cat
                    ]
                    pool = diff_cat or vip_slots or diff_zone_candidates
                    actual_sid = random.choice(pool[:6] if len(pool) > 6 else pool)
                else:
                    diff_cat = [
                        sid for sid in diff_same_type
                        if self.get_slot_location(sid)[0] != assigned_cat
                    ]
                    pool = diff_cat or diff_zone_candidates
                    actual_sid = random.choice(pool[:6] if len(pool) > 6 else pool)
                status = "WRONG_ZONE"
            elif same_zone_empty:
                actual_sid = random.choice(same_zone_empty[:5])
                status = "WRONG_SLOT"

        actual_cat, actual_subz = self.get_slot_location(actual_sid)
        actual_slot_obj = self.slots.get(actual_sid)
        actual_stype = actual_slot_obj.slot_type if actual_slot_obj else ""
        assigned_stype = assigned_slot_obj.slot_type if assigned_slot_obj else ""

        if actual_sid == assigned_sid:
            status = "OK"
            reason = f"Cảm biến tại ô {actual_sid} xác nhận xe đỗ đúng vị trí."
        elif conflict_with_plate:
            reason = (
                f"XUNG ĐỘT: Xe đỗ nhầm vào ô {actual_sid} đang hẹn cho xe {conflict_with_plate}! "
                f"Khi cập nhật sẽ tự đổi ô an toàn cho xe {conflict_with_plate}."
            )
        elif status == "WRONG_SLOT":
            reason = (
                f"Xe đỗ lệch từ ô {assigned_sid} sang ô {actual_sid} cùng phân khu. "
                f"Cần cập nhật sơ đồ."
            )
        else:
            extra = []
            if actual_stype == "vip" and not is_vip_vehicle:
                extra.append("Xe thường đỗ nhầm vào ô VIP B1 (+20% phụ thu)")
            if v_type == "Motorbike" and actual_cat == "Ngoai San" and assigned_cat == "Nha Tang":
                extra.append("Xe máy chạy ra Ngoài sân thay vì vào Nhà tầng có mái che")
            elif v_type == "Motorbike" and actual_sid.startswith("SB_"):
                extra.append("Xe máy đỗ nhầm sang khu vực Sân Ô Tô")
            elif v_type != "Motorbike" and (actual_sid.startswith("SA_") or actual_sid.startswith("T")):
                extra.append("Ô tô đỗ nhầm sang phân khu dành cho Xe Máy")
            elif actual_cat != assigned_cat:
                extra.append("Xe di chuyển sai khu vực / khác tầng so với điều phối cổng vào")
            elif actual_stype != assigned_stype:
                extra.append("Đỗ vào ô khác loại quy định ban đầu")

            detail_note = "; ".join(extra) if extra else "Xe đỗ khác phân khu / sai quy định bãi đỗ"
            reason = f"{detail_note} (Chỉ định: {assigned_sid} -> Cảm biến báo: {actual_sid})."

        return {
            "assigned_slot": assigned_sid,
            "assigned_cat": assigned_cat,
            "assigned_subzone": assigned_subz,
            "assigned_slot_type": assigned_stype,
            "actual_slot": actual_sid,
            "actual_cat": actual_cat,
            "actual_subzone": actual_subz,
            "actual_slot_type": actual_stype,
            "status": status,
            "is_match": (actual_sid == assigned_sid),
            "conflict_with_plate": conflict_with_plate,
            "reason": reason,
        }

    def complete_sensor_scan_for_entry(self, ticket_code: str, mode: str = "random") -> dict:
        """Hoan tat qua trinh cho cam bien cho 1 xe trong hang cho (chuyen sang OK hoac canh bao sai)"""
        entry = next((it for it in self.sensor_queue if it.get("ticket_code") == ticket_code), None)
        if not entry:
            return None

        assigned_sid = entry["assigned_slot"]
        slot = self.slots.get(assigned_sid)
        if not slot or not slot.is_occupied or not slot.current_vehicle:
            return None

        vehicle = slot.current_vehicle
        sim = self.simulate_sensor_actual_slot(vehicle, assigned_sid, mode=mode)

        entry["actual_slot"] = sim["actual_slot"]
        entry["actual_cat"] = sim["actual_cat"]
        entry["actual_subzone"] = sim["actual_subzone"]
        entry["reason"] = sim["reason"]
        entry["remaining_sec"] = 0.0
        entry["conflict_with_plate"] = sim.get("conflict_with_plate")

        if not entry.get("counted", False):
            entry["counted"] = True
            self.sensor_stats["total"] += 1
            if sim["is_match"]:
                self.sensor_stats["ok"] += 1
            elif sim["status"] == "WRONG_SLOT":
                self.sensor_stats["wrong_slot"] += 1
            else:
                self.sensor_stats["wrong_zone"] += 1

        if sim["is_match"]:
            entry["status"] = "OK"
            vehicle.parking_status = "OK"
            vehicle.parking_status_note = ""
            self._upsert_history_status(
                ticket_code,
                "VÀO CHỖ THÀNH CÔNG",
                sim["actual_slot"],
                vehicle.license_plate,
                entry["vehicle_type_disp"],
                "-"
            )
            JSONHandler.log_audit(f"Cảm biến xác nhận xe {vehicle.license_plate} ({ticket_code}) đỗ ĐÚNG ô {sim['actual_slot']}.")
        else:
            entry["status"] = sim["status"]
            vehicle.parking_status = "WRONG_PENDING"
            vehicle.parking_status_note = sim["reason"]
            act_lbl = "ĐỖ SAI Ô (Chờ XN)" if sim["status"] == "WRONG_SLOT" else "SAI BÃI (Chờ XN)"
            self._upsert_history_status(
                ticket_code,
                act_lbl,
                f"{assigned_sid}->{sim['actual_slot']}",
                vehicle.license_plate,
                entry["vehicle_type_disp"],
                "-"
            )
            JSONHandler.log_audit(f"Cảnh báo cảm biến xe {vehicle.license_plate} ({ticket_code}): xếp {assigned_sid} nhưng phát hiện ở {sim['actual_slot']}.")

        self.save_state()
        return entry

    def rescan_queue_entry(self, ticket_code: str, mode: str = "random") -> dict:
        """Quet lai cam bien cho 1 dong dang theo doi (dung khi trinh bay demo hoac kiem tra lai tin hieu)"""
        entry = next((it for it in self.sensor_queue if it.get("ticket_code") == ticket_code), None)
        if not entry or entry.get("status") in ("RESOLVED", "EXITED"):
            return None

        assigned_sid = entry["assigned_slot"]
        slot = self.slots.get(assigned_sid)
        if not slot or not slot.is_occupied or not slot.current_vehicle:
            return None

        if entry.get("counted", False):
            old_st = entry.get("status")
            self.sensor_stats["total"] = max(0, self.sensor_stats["total"] - 1)
            if old_st == "OK":
                self.sensor_stats["ok"] = max(0, self.sensor_stats["ok"] - 1)
            elif old_st == "WRONG_SLOT":
                self.sensor_stats["wrong_slot"] = max(0, self.sensor_stats["wrong_slot"] - 1)
            elif old_st == "WRONG_ZONE":
                self.sensor_stats["wrong_zone"] = max(0, self.sensor_stats["wrong_zone"] - 1)
            entry["counted"] = False

        slot.current_vehicle.parking_status = "IN_TRANSIT"
        slot.current_vehicle.parking_status_note = ""
        entry["status"] = "IN_TRANSIT"
        entry["actual_slot"] = None
        entry["remaining_sec"] = 0.0
        return self.complete_sensor_scan_for_entry(ticket_code, mode=mode)

    def relocate_vehicle(self, from_slot_id: str, to_slot_id: str, status: str = "WRONG_SLOT", note: str = "") -> tuple:
        """
        Chuyen xe tu o du kien (from_slot_id) sang o cam bien bao thuc te (to_slot_id),
        ho tro tu dong tai dieu phoi neu to_slot_id dang tam hen 1 xe khac o trang thai IN_TRANSIT / WRONG_PENDING.
        """
        from_sid = self.normalize_slot_id(from_slot_id)
        to_sid = self.normalize_slot_id(to_slot_id)

        from_slot = self.slots.get(from_sid)
        to_slot = self.slots.get(to_sid)
        if not from_slot or not from_slot.is_occupied or not from_slot.current_vehicle:
            return False, f"Không tìm thấy xe đang đỗ tại ô {from_sid}!"
        if not to_slot:
            return False, f"Ô đích {to_sid} không tồn tại trên sơ đồ!"

        vehicle = from_slot.current_vehicle
        if from_sid == to_sid:
            vehicle.expected_slot = from_sid
            vehicle.parking_status = "OK"
            vehicle.parking_status_note = ""
            self.save_state()
            return True, f"Xe {vehicle.license_plate} đã xác nhận đỗ đúng ô {from_sid}."

        displaced_msg = ""
        if to_slot.is_occupied and to_slot.current_vehicle:
            displaced_v = to_slot.current_vehicle
            disp_status = getattr(displaced_v, "parking_status", "OK")
            if disp_status not in ("IN_TRANSIT", "WRONG_PENDING"):
                return False, f"Ô {to_sid} hiện đang có xe {displaced_v.license_plate} đậu cố định, không thể chuyển sang!"

            # Tim o thay the an toan cho xe bi chiem cho (co the tan dung chinh from_sid neu hop loai xe)
            _, to_subz = self.get_slot_location(to_sid)
            rep_sid = self._find_replacement_slot(
                displaced_v,
                to_subz,
                exclude_slots={to_sid},
                extra_free_slot=from_sid
            )
            if not rep_sid:
                return False, f"Ô {to_sid} đang chờ xe {displaced_v.license_plate} vào và bãi cho loại xe này đã hết chỗ trống thay thế!"

            # Go ca 2 xe ra khoi o cu truoc de tranh xung dot khi hoan doi (dac biet neu rep_sid == from_sid)
            from_slot.remove_vehicle()
            to_slot.remove_vehicle()

            rep_slot = self.slots.get(rep_sid)
            rep_slot.park_vehicle(displaced_v)
            if disp_status == "IN_TRANSIT":
                displaced_v.expected_slot = rep_sid
            displaced_v.parking_status_note = f"Tự động chuyển từ {to_sid} sang {rep_sid} do bị xe {vehicle.license_plate} chiếm chỗ"

            rep_cat, rep_subz = self.get_slot_location(rep_sid)
            disp_q = next((q for q in self.sensor_queue if q.get("ticket_code") == displaced_v.ticket_code), None)
            if disp_q:
                disp_q["assigned_slot"] = rep_sid
                disp_q["assigned_cat"] = rep_cat
                disp_q["assigned_subzone"] = rep_subz
                if disp_q.get("status") == "IN_TRANSIT":
                    disp_q["reason"] = f"Chuyển hướng sang {rep_sid} do {to_sid} bị {vehicle.license_plate} đỗ nhầm"
                    self._upsert_history_status(
                        displaced_v.ticket_code,
                        "ĐANG VÀO BÃI...",
                        rep_sid,
                        displaced_v.license_plate,
                        disp_q.get("vehicle_type_disp", "Xe"),
                        "-"
                    )
            displaced_msg = f" (Đã tự động đổi ô cho xe {displaced_v.license_plate}: {to_sid} -> {rep_sid})"
            JSONHandler.log_audit(f"Tự động tái điều phối xe {displaced_v.license_plate} từ {to_sid} sang {rep_sid} do {to_sid} bị xe {vehicle.license_plate} đỗ nhầm.")
        else:
            from_slot.remove_vehicle()

        to_slot.park_vehicle(vehicle)

        if not getattr(vehicle, "expected_slot", ""):
            vehicle.expected_slot = from_sid
        vehicle.parking_status = status if status in ("OK", "WRONG_SLOT", "WRONG_ZONE") else "WRONG_SLOT"
        vehicle.parking_status_note = note or f"Xếp tại {vehicle.expected_slot}, đỗ thực tế ở {to_sid}"

        # Dong bo lai giam gia thoi tiet neu xe duoc dieu chinh giua Ngoai San va Trong Nha
        to_cat, to_subz = self.get_slot_location(to_sid)
        if to_cat != "Ngoai San" and getattr(vehicle, "is_weather_discounted", False):
            vehicle.is_weather_discounted = False
            vehicle.discount_reason = ""

        vtype_name = getattr(vehicle, "__class__", None).__name__ if vehicle else "StandardCar"
        vtype_disp = VTYPE_DISPLAY_MAP.get(vtype_name, vtype_name)
        tag_lbl = "Sai bãi" if vehicle.parking_status == "WRONG_ZONE" else "Lệch ô"
        self._upsert_history_status(
            vehicle.ticket_code,
            f"ĐÃ CẬP NHẬT ({tag_lbl})",
            f"{from_sid}->{to_sid}",
            vehicle.license_plate,
            vtype_disp,
            "-"
        )
        JSONHandler.log_audit(
            f"Cảm biến phát hiện xe {vehicle.license_plate} ({vehicle.ticket_code}) đỗ {tag_lbl.lower()}: "
            f"Xếp {from_sid} -> Thực tế {to_sid}. Nhân viên đã xác nhận cập nhật sơ đồ.{displaced_msg}"
        )
        self.save_state()
        return True, f"Đã cập nhật sơ đồ: {from_sid} (Trống) -> {to_sid} ({vehicle.license_plate}){displaced_msg}"

    def resolve_queue_entry(self, ticket_code: str) -> tuple:
        """Xu ly cap nhat so do cho 1 xe dang bao sai vi tri trong hang cho"""
        entry = next((it for it in self.sensor_queue if it.get("ticket_code") == ticket_code), None)
        if not entry:
            return False, "Không tìm thấy xe trong hàng chờ!"
        if entry.get("status") not in ("WRONG_SLOT", "WRONG_ZONE"):
            return False, "Xe này không ở trạng thái cần cập nhật."

        from_sid = entry["assigned_slot"]
        to_sid = entry["actual_slot"]
        ok, msg = self.relocate_vehicle(from_sid, to_sid, status=entry["status"], note=entry.get("reason", ""))
        if ok:
            entry["status"] = "RESOLVED"
            entry["reason"] = f"Đã cập nhật sơ đồ ({from_sid} -> {to_sid})"
            self.sensor_stats["resolved"] += 1
        return ok, msg

    def resolve_all_wrong_entries(self) -> dict:
        """Cap nhat tat ca cac xe do sai trong hang cho (uu tien xe co o dich dang trong truoc de tranh xung dot)"""
        wrong_entries = [it for it in self.sensor_queue if it.get("status") in ("WRONG_SLOT", "WRONG_ZONE")]
        # Sap xep: cac o dich chua co ai chiem se cap nhat truoc, giai phong o cu
        wrong_entries.sort(
            key=lambda it: 0 if (self.slots.get(it.get("actual_slot", "")) and not self.slots[it["actual_slot"]].is_occupied) else 1
        )
        success_count = 0
        fail_msgs = []
        last_slot = None
        for entry in wrong_entries:
            ok, msg = self.resolve_queue_entry(entry["ticket_code"])
            if ok:
                success_count += 1
                last_slot = entry.get("actual_slot")
            else:
                fail_msgs.append(f"{entry.get('license_plate')}: {msg}")
        return {"updated": success_count, "failed": fail_msgs, "last_slot": last_slot}

    def clear_completed_queue_entries(self) -> int:
        """Don cac dong da hoan tat (OK, RESOLVED, EXITED) khoi danh sach hien thi hang cho"""
        before = len(self.sensor_queue)
        self.sensor_queue = [
            it for it in self.sensor_queue
            if it.get("status") in ("IN_TRANSIT", "WRONG_SLOT", "WRONG_ZONE")
        ]
        return before - len(self.sensor_queue)

    def get_sensor_queue_counts(self) -> dict:
        """Dem nhanh so luong xe dang vao va xe dang bao sai can xu ly"""
        in_transit = sum(1 for it in self.sensor_queue if it.get("status") == "IN_TRANSIT")
        wrong = sum(1 for it in self.sensor_queue if it.get("status") in ("WRONG_SLOT", "WRONG_ZONE"))
        ok = sum(1 for it in self.sensor_queue if it.get("status") == "OK")
        resolved = sum(1 for it in self.sensor_queue if it.get("status") == "RESOLVED")
        return {
            "in_transit": in_transit,
            "wrong": wrong,
            "ok": ok,
            "resolved": resolved,
            "total_queue": len(self.sensor_queue)
        }

    def search_vehicle(self, query: str) -> str:
        """Tim vi tri do cua xe theo bien so, ma ve hoac chuoi lua chon, tra ve slot_id hoac None"""
        if not query:
            return None
        q = query.strip().upper()
        if "|" in q:
            parts = [p.strip() for p in q.split("|")]
            q = parts[0]

        norm_id = self.normalize_slot_id(q)
        if norm_id in self.slots and self.slots[norm_id].is_occupied:
            return norm_id

        for sid, s in self.slots.items():
            if s.is_occupied and s.current_vehicle:
                v = s.current_vehicle
                if v.license_plate.upper() == q or v.ticket_code.upper() == q or q in v.ticket_code.upper():
                    return sid
        return None
        
    def get_shift_summary(self, shift_name: str) -> dict:
        """Lay du lieu tong hop so lieu ca truc phuc vu chot ca va kiem toan"""
        today_str = datetime.now().strftime('%Y-%m-%d')
        records = []
        if os.path.exists("financial_records.json"):
            with open("financial_records.json", "r", encoding="utf-8") as f:
                try: 
                    all_records = json.load(f)
                    records = [rec for rec in all_records if rec.get('checkout_time', '').startswith(today_str)]
                except Exception: pass
                
        parked_cars = []
        for sid, slot in self.slots.items():
            if sid == slot.slot_id and slot.is_occupied and slot.current_vehicle:
                v = slot.current_vehicle
                cat, subz = self.get_slot_location(sid)
                parked_cars.append({
                    "slot_id": f"{sid} ({cat} - {subz})",
                    "license_plate": v.license_plate,
                    "ticket_code": v.ticket_code,
                    "entry_time": v.entry_time.strftime('%Y-%m-%d %H:%M:%S'),
                    "vehicle_type": v.__class__.__name__
                })

        total_revenue = 0
        bike_count = 0
        bike_rev = 0
        car_count = 0
        car_rev = 0
        vip_count = 0
        vip_rev = 0
        monthly_count = 0
        tampered_logs = []

        for rec in records:
            fee = float(rec.get('fee_raw', 0))
            total_revenue += fee
            if rec.get('is_monthly'):
                monthly_count += 1
            else:
                sid = rec.get('slot_id', '')
                stype = rec.get('slot_type', '')
                if 'VIP' in sid or stype == 'vip':
                    vip_count += 1
                    vip_rev += fee
                elif sid.startswith('SA_') or sid.startswith('T'):
                    bike_count += 1
                    bike_rev += fee
                else:
                    car_count += 1
                    car_rev += fee

            # Kiểm toán mã hóa AES đối với từng giao dịch
            try:
                decrypted_fee = float(SecurityManager.decrypt_data(rec['fee_encrypted']))
                if fee != decrypted_fee:
                    tampered_logs.append(
                        f"Xe {rec.get('license_plate')}: Báo cáo {fee:,.0f} đ != Giải mã AES {decrypted_fee:,.0f} đ"
                    )
            except Exception:
                tampered_logs.append(f"Xe {rec.get('license_plate')}: Lỗi giải mã AES (khóa bị hỏng hoặc dữ liệu bị sửa).")

        return {
            "shift_name": shift_name,
            "today_str": today_str,
            "records": records,
            "parked_cars": parked_cars,
            "total_revenue": total_revenue,
            "total_exited": len(records),
            "bike_count": bike_count,
            "bike_rev": bike_rev,
            "car_count": car_count,
            "car_rev": car_rev,
            "vip_count": vip_count,
            "vip_rev": vip_rev,
            "monthly_count": monthly_count,
            "parked_count": len(parked_cars),
            "tampered_logs": tampered_logs,
            "is_tampered": len(tampered_logs) > 0
        }

    def export_shift_report(self, file_path, shift_name, staff_name="admin"):
        """Xuat bao cao CSV ca truc day du, kem Ma Bao Cao doc nhat va Chu Ky So HMAC-SHA256"""
        import random
        summary = self.get_shift_summary(shift_name)
        today_str = summary["today_str"]
        records = summary["records"]
        parked_cars = summary["parked_cars"]
        total_revenue = summary["total_revenue"]

        # 1. Sinh ma bao cao duy nhat (Unique Shift Report Code)
        clean_shift = "SANG" if "Sáng" in shift_name else ("CHIEU" if "Chiều" in shift_name else "DEM")
        rand_code = random.randint(1000, 9999)
        report_code = f"BC-{datetime.now().strftime('%Y%m%d')}-{clean_shift}-{rand_code}"
        export_time_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # 2. Xay dung payload de ky chu ky so HMAC-SHA256
        tx_tokens = []
        for rec in records:
            fee_num = int(float(rec.get('fee_raw', 0)))
            tx_tokens.append(f"{rec.get('ticket_code')}:{rec.get('license_plate')}:{fee_num}")
        payload_to_sign = f"{report_code}|{staff_name}|{shift_name}|{today_str}|{int(float(total_revenue))}|" + ";".join(tx_tokens)
        hmac_sig = SecurityManager.generate_hmac(payload_to_sign)

        # 3. Ghi file CSV chuan UTF-8 with BOM (mo duoc tieng Viet tren Excel)
        with open(file_path, "w", newline='', encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow([f"=== BÁO CÁO DOANH THU CA TRỰC: {shift_name} ({today_str}) ==="])
            writer.writerow(["Mã Báo Cáo:", report_code])
            writer.writerow(["Người Lập Báo Cáo:", staff_name])
            writer.writerow(["Ca Làm Việc:", shift_name])
            writer.writerow(["Ngày Báo Cáo:", today_str])
            writer.writerow(["Thời Gian Xuất:", export_time_str])
            writer.writerow(["Tổng Doanh Thu Ca:", f"{total_revenue:,.0f} VNĐ"])
            writer.writerow([])
            
            writer.writerow(["[1]. DANH SÁCH GIAO DỊCH ĐÃ THANH TOÁN (RỜI BÃI TRONG NGÀY)"])
            writer.writerow(["Mã Vé", "Biển Số", "Vị Trí", "Giờ Vào", "Giờ Ra", "Thời Gian Đỗ (Giờ)", "Loại Vé", "Doanh Thu (VNĐ)"])
            
            for rec in records:
                fee = rec.get('fee_raw', 0)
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
            writer.writerow(["", "", "", "", "", "", "TỔNG THU TRONG NGÀY:", f"{total_revenue:,.0f} VNĐ"])
            writer.writerow([])
            writer.writerow([])
            
            writer.writerow(["[2]. DANH SÁCH XE ĐANG TỒN BÃI (CHƯA THANH TOÁN)"])
            writer.writerow(["Mã Vé", "Biển Số", "Vị Trí Ô Đỗ", "Giờ Vào Bãi", "Loại Xe", "Loại Vé", "Trạng Thái"])
            vtype_display_map = {
                "Motorbike": "Xe máy", "StandardCar": "Ô tô con", "LargeCar": "Ô tô lớn / Xe tải",
                "Car": "Ô tô", "MiniCar": "Ô tô con (Mini)", "LuxuryCar": "Xe sang VIP"
            }
            for car in parked_cars:
                ticket_type = "Vé Tháng" if car['license_plate'] in self.monthly_passes else "Vé Lượt"
                vtype_lbl = vtype_display_map.get(car['vehicle_type'], car['vehicle_type'])
                writer.writerow([
                    car['ticket_code'], car['license_plate'], car['slot_id'],
                    car['entry_time'], vtype_lbl, ticket_type, "Đang đỗ"
                ])
            writer.writerow(["", "", "", "", "", "TỔNG SỐ XE TỒN:", f"{len(parked_cars)} xe"])
            writer.writerow([])
            writer.writerow([])

            # 4. Ghi Chu Ky So HMAC o cuoi file
            writer.writerow(["=== CHỮ KÝ SỐ XÁC THỰC BẢO MẬT (CHỐNG GIAN LẬN SỬA FILE CSV) ==="])
            writer.writerow(["Mã chữ ký số HMAC-SHA256:", hmac_sig])
            writer.writerow(["Lưu ý an toàn:", "Mọi hành vi mở file sửa đổi số tiền hoặc biển số sẽ làm sai lệch chữ ký số và bị hệ thống phát hiện ngay lập tức."])

        # 5. Ghi vet kiem toan vinh vien vao he thong
        JSONHandler.log_audit(f"Tài khoản '{staff_name}' chốt ca và xuất báo cáo CSV [{report_code}] cho ca '{shift_name}'. Doanh thu: {total_revenue:,.0f} đ ({len(records)} lượt xe).")

        report_log_item = {
            "report_code": report_code,
            "export_time": export_time_str,
            "staff_name": staff_name,
            "shift_name": shift_name,
            "total_revenue": total_revenue,
            "record_count": len(records),
            "file_path": os.path.abspath(file_path),
            "signature": hmac_sig,
            "is_read": False
        }
        self.add_shift_report_log(report_log_item)

        return {
            "report_code": report_code,
            "export_time": export_time_str,
            "total_revenue": total_revenue,
            "record_count": len(records),
            "signature": hmac_sig,
            "file_path": os.path.abspath(file_path),
            "staff_name": staff_name,
            "shift_name": shift_name
        }

    # ================= QUẢN LÝ LỊCH SỬ BÁO CÁO & CHUÔNG THÔNG BÁO =================

    def get_shift_reports_file(self) -> str:
        """Đường dẫn lưu danh sách báo cáo đã xuất"""
        data_dir = "data"
        if not os.path.exists(data_dir):
            try:
                os.makedirs(data_dir, exist_ok=True)
            except Exception:
                pass
        return os.path.join(data_dir, "shift_reports.json")

    def load_shift_reports(self, filter_mode: str = "all") -> list:
        """Đọc lịch sử xuất file báo cáo CSV theo chế độ lọc: 'all', 'active', 'archived', 'unread'"""
        fpath = self.get_shift_reports_file()
        reports = []
        if os.path.exists(fpath):
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        reports = data
            except Exception:
                reports = []
        
        if filter_mode == "active":
            return [r for r in reports if not r.get("is_archived", False)]
        elif filter_mode == "archived":
            return [r for r in reports if r.get("is_archived", False)]
        elif filter_mode == "unread":
            return [r for r in reports if not r.get("is_read", False) and not r.get("is_archived", False)]
        return reports

    def save_shift_reports(self, reports: list):
        """Lưu lại danh sách lịch sử báo cáo"""
        fpath = self.get_shift_reports_file()
        try:
            with open(fpath, "w", encoding="utf-8") as f:
                json.dump(reports, f, indent=4, ensure_ascii=False)
        except Exception:
            pass

    def add_shift_report_log(self, report_info: dict):
        """Thêm 1 bản ghi báo cáo mới vào đầu danh sách lịch sử"""
        report_info["is_archived"] = False
        reports = self.load_shift_reports(filter_mode="all")
        reports.insert(0, report_info)
        reports = reports[:300]  # Lưu tối đa 300 báo cáo gần nhất
        self.save_shift_reports(reports)

    def mark_reports_as_read(self, report_code: str = None):
        """Đánh dấu báo cáo đã xem (Xóa thông báo chuông)"""
        reports = self.load_shift_reports(filter_mode="all")
        updated = False
        for r in reports:
            if report_code is None or r.get("report_code") == report_code:
                if not r.get("is_read", False):
                    r["is_read"] = True
                    updated = True
        if updated:
            self.save_shift_reports(reports)

    def archive_report(self, report_code: str) -> bool:
        """Chuyển 1 báo cáo vào Kho Lưu Trữ (ẩn khỏi danh sách thông báo chính)"""
        reports = self.load_shift_reports(filter_mode="all")
        updated = False
        for r in reports:
            if r.get("report_code") == report_code:
                r["is_archived"] = True
                r["is_read"] = True
                updated = True
                break
        if updated:
            self.save_shift_reports(reports)
        return updated

    def archive_all_read_reports(self) -> int:
        """Lưu trữ toàn bộ các báo cáo đã đọc vào Kho Lưu Trữ"""
        reports = self.load_shift_reports(filter_mode="all")
        count = 0
        for r in reports:
            if r.get("is_read", False) and not r.get("is_archived", False):
                r["is_archived"] = True
                count += 1
        if count > 0:
            self.save_shift_reports(reports)
        return count

    def unarchive_report(self, report_code: str) -> bool:
        """Khôi phục báo cáo từ Kho Lưu Trữ trở lại danh sách hiện tại"""
        reports = self.load_shift_reports(filter_mode="all")
        updated = False
        for r in reports:
            if r.get("report_code") == report_code:
                r["is_archived"] = False
                updated = True
                break
        if updated:
            self.save_shift_reports(reports)
        return updated

    def delete_report(self, report_code: str) -> bool:
        """Xóa vĩnh viễn 1 báo cáo khỏi danh sách"""
        reports = self.load_shift_reports(filter_mode="all")
        new_reports = [r for r in reports if r.get("report_code") != report_code]
        if len(new_reports) != len(reports):
            self.save_shift_reports(new_reports)
            return True
        return False

    def delete_all_read_reports(self) -> int:
        """Xóa vĩnh viễn toàn bộ các báo cáo đã đọc khỏi hệ thống"""
        reports = self.load_shift_reports(filter_mode="all")
        new_reports = [r for r in reports if not r.get("is_read", False)]
        deleted_count = len(reports) - len(new_reports)
        if deleted_count > 0:
            self.save_shift_reports(new_reports)
        return deleted_count

    def get_unread_reports_count(self) -> int:
        """Đếm số lượng báo cáo CSV mới chưa đọc và chưa lưu trữ"""
        reports = self.load_shift_reports(filter_mode="all")
        return sum(1 for r in reports if not r.get("is_read", False) and not r.get("is_archived", False))

    def get_active_reports_count(self) -> int:
        """Đếm số lượng báo cáo đang hoạt động (chưa lưu trữ)"""
        reports = self.load_shift_reports(filter_mode="all")
        return sum(1 for r in reports if not r.get("is_archived", False))

    def get_archived_reports_count(self) -> int:
        """Đếm số lượng báo cáo trong Kho Lưu Trữ"""
        reports = self.load_shift_reports(filter_mode="all")
        return sum(1 for r in reports if r.get("is_archived", False))

    def verify_csv_report(self, file_path: str) -> dict:
        """Kiem tra va doi soat file CSV: xac thuc chu ky HMAC va phat hien sua doi so tien"""
        if not os.path.exists(file_path):
            return {"valid": False, "error": "File không tồn tại."}

        try:
            with open(file_path, "r", encoding="utf-8-sig") as f:
                lines = [line.strip() for line in f.readlines()]
        except Exception as e:
            return {"valid": False, "error": f"Không thể đọc file CSV: {e}"}

        report_code = ""
        staff_name = ""
        shift_name = ""
        file_hmac_sig = ""
        csv_records = []
        csv_total_revenue = 0

        today_str = ""
        in_transactions = False
        for line in lines:
            if not line: continue
            if "Mã Báo Cáo:" in line:
                parts = line.split(",")
                if len(parts) >= 2: report_code = parts[1].strip()
            elif "Người Lập Báo Cáo:" in line:
                parts = line.split(",")
                if len(parts) >= 2: staff_name = parts[1].strip()
            elif "Ca Làm Việc:" in line:
                parts = line.split(",")
                if len(parts) >= 2: shift_name = parts[1].strip()
            elif "Ngày Báo Cáo:" in line:
                parts = line.split(",")
                if len(parts) >= 2: today_str = parts[1].strip()
            elif "Mã chữ ký số HMAC-SHA256:" in line:
                parts = line.split(",")
                if len(parts) >= 2: file_hmac_sig = parts[1].strip()
            elif "[1]. DANH SÁCH GIAO DỊCH" in line:
                in_transactions = True
                continue
            elif in_transactions and ("TỔNG THU TRONG NGÀY:" in line or "[2]." in line):
                in_transactions = False
            elif in_transactions:
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 8 and parts[0] != "Mã Vé" and parts[0].startswith("TK-"):
                    try:
                        fee_val = float(parts[7].replace("VNĐ", "").replace(",", "").strip())
                    except Exception:
                        fee_val = 0
                    csv_records.append({
                        "ticket_code": parts[0],
                        "license_plate": parts[1],
                        "slot_id": parts[2],
                        "checkout_time": parts[4],
                        "fee_raw": fee_val
                    })
                    csv_total_revenue += fee_val

        if not file_hmac_sig:
            return {
                "valid": False,
                "error": "File CSV này KHÔNG CÓ chữ ký số bảo mật HMAC! Có thể là file ngoài hoặc đã bị xóa dòng chữ ký."
            }

        # 1. Tinh lai chu ky HMAC tu noi dung file CSV
        if not today_str:
            today_str = datetime.now().strftime('%Y-%m-%d')
            if len(report_code.split("-")) >= 2:
                d_part = report_code.split("-")[1]
                if len(d_part) == 8:
                    today_str = f"{d_part[:4]}-{d_part[4:6]}-{d_part[6:]}"

        tx_tokens = []
        for rec in csv_records:
            fee_num = int(float(rec.get('fee_raw', 0)))
            tx_tokens.append(f"{rec.get('ticket_code')}:{rec.get('license_plate')}:{fee_num}")
        payload_to_verify = f"{report_code}|{staff_name}|{shift_name}|{today_str}|{int(float(csv_total_revenue))}|" + ";".join(tx_tokens)
        computed_hmac = SecurityManager.generate_hmac(payload_to_verify)

        hmac_matches = (computed_hmac.strip().upper() == file_hmac_sig.strip().upper())

        # 2. Doi chieu tung dong voi co so du lieu goc financial_records.json
        db_records = {}
        if os.path.exists("financial_records.json"):
            try:
                with open("financial_records.json", "r", encoding="utf-8") as f:
                    all_db = json.load(f)
                    for r in all_db:
                        db_records[r.get("ticket_code")] = r
            except Exception: pass

        tampered_rows = []
        for rec in csv_records:
            tcode = rec["ticket_code"]
            if tcode in db_records:
                db_item = db_records[tcode]
                db_fee = float(db_item.get("fee_raw", 0))
                csv_fee = float(rec["fee_raw"])
                if db_fee != csv_fee:
                    tampered_rows.append({
                        "ticket_code": tcode,
                        "license_plate": rec["license_plate"],
                        "csv_fee": csv_fee,
                        "db_fee": db_fee,
                        "diff": db_fee - csv_fee
                    })

        # 3. Kiem tra xem ma bao cao nay co ton tai trong audit log khong
        audit_found = False
        audit_file = "data/audit_logs.json"
        if os.path.exists(audit_file):
            try:
                with open(audit_file, "r", encoding="utf-8") as f:
                    if report_code in f.read():
                        audit_found = True
            except Exception: pass

        is_valid = (hmac_matches and len(tampered_rows) == 0)

        return {
            "valid": is_valid,
            "hmac_matches": hmac_matches,
            "report_code": report_code,
            "staff_name": staff_name,
            "shift_name": shift_name,
            "csv_total_revenue": csv_total_revenue,
            "csv_record_count": len(csv_records),
            "tampered_rows": tampered_rows,
            "audit_found": audit_found,
            "file_hmac_sig": file_hmac_sig,
            "computed_hmac": computed_hmac
        }
    
    def save_state(self):
        """Luu trang thai bai do xe hien tai xuong file JSON (200 o chuan)"""
        data = {}
        for sid, slot in self.slots.items():
            if sid != slot.slot_id:
                continue
            if slot.is_occupied and slot.current_vehicle:
                v = slot.current_vehicle
                data[sid] = {
                    "is_occupied": True,
                    "slot_type": slot.slot_type,
                    "category": slot.category,
                    "zone_name": slot.zone_name,
                    "vehicle": {
                        "license_plate": v.license_plate,
                        "vehicle_type": v.__class__.__name__,
                        "ticket_code": v.ticket_code,
                        "length": getattr(v, "length", 0),
                        "width": getattr(v, "width", 0),
                        "entry_time": v.entry_time.strftime('%Y-%m-%d %H:%M:%S'),
                        "is_weather_discounted": getattr(v, 'is_weather_discounted', False),
                        "discount_reason": getattr(v, 'discount_reason', ''),
                        "expected_slot": getattr(v, 'expected_slot', sid),
                        "parking_status": getattr(v, 'parking_status', 'OK'),
                        "parking_status_note": getattr(v, 'parking_status_note', '')
                    }
                }
            else:
                data[sid] = {
                    "is_occupied": False,
                    "slot_type": slot.slot_type,
                    "category": slot.category,
                    "zone_name": slot.zone_name
                }
                
        with open("slots_state.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

    def load_state(self):
        """Doc va phuc hoi trang thai bai do xe"""
        from models.vehicle import MiniCar, StandardCar, LargeCar, Motorbike, LuxuryCar

        if not os.path.exists("slots_state.json"): return

        with open("slots_state.json", "r", encoding="utf-8") as f:
            try: data = json.load(f)
            except Exception: return

        for slot_id, info in data.items():
            norm_id = self.normalize_slot_id(slot_id)
            if norm_id in self.slots and info.get("is_occupied"):
                v_data = info.get("vehicle", {})
                plate = v_data.get("license_plate", v_data.get("plate", "UNKNOWN"))
                v_type = v_data.get("vehicle_type", v_data.get("type", "StandardCar"))
                
                if v_type == "MiniCar": v = MiniCar(plate)
                elif v_type == "StandardCar": v = StandardCar(plate)
                elif v_type == "LargeCar": v = LargeCar(plate)
                elif v_type == "LuxuryCar": v = LuxuryCar(plate)
                else: v = Motorbike(plate)
                
                v.ticket_code = v_data.get("ticket_code", v.ticket_code)
                v.length = v_data.get("length", 0)
                v.width = v_data.get("width", 0)
                v.is_weather_discounted = v_data.get("is_weather_discounted", False)
                v.discount_reason = v_data.get("discount_reason", "")
                v.expected_slot = v_data.get("expected_slot", norm_id)
                loaded_pstatus = v_data.get("parking_status", "OK")
                if loaded_pstatus in ("IN_TRANSIT", "WRONG_PENDING"):
                    loaded_pstatus = "OK"
                v.parking_status = loaded_pstatus
                v.parking_status_note = v_data.get("parking_status_note", "")
                try:
                    v.entry_time = datetime.strptime(v_data.get("entry_time"), '%Y-%m-%d %H:%M:%S')
                except Exception: pass
                
                self.slots[norm_id].current_vehicle = v
                self.slots[norm_id].is_occupied = True
