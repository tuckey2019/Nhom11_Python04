from models.vehicle import Vehicle

class ParkingSlot:
    def __init__(self, slot_id: str, slot_type: str = "standard", category: str = "", zone_name: str = ""):
        self.slot_id = slot_id              # Vi du: "SA_01", "T1_05", "B1_01"
        self.slot_type = slot_type          # "motorbike_eco", "motorbike_std", "compact", "standard", "vip", "large"
        self.category = category            # "Ngoai San", "Nha Tang", "Tang Ham"
        self.zone_name = zone_name          # "San Xe May", "San O To", "Tang 1 (Xe May)", "Ham O To B1", etc.
        self.is_occupied = False            # Trang thai (Trong / Dang do)
        self.current_vehicle = None         # Chua doi tuong Vehicle neu co xe

    def park_vehicle(self, vehicle: Vehicle) -> bool:
        """Thuc hien do xe vao vi tri"""
        if self.is_occupied:
            return False
        self.current_vehicle = vehicle
        self.is_occupied = True
        return True

    def remove_vehicle(self) -> Vehicle:
        """Lay xe ra khoi vi tri va tra ve chiec xe do de tinh tien"""
        if not self.is_occupied:
            return None
        vehicle = self.current_vehicle
        self.current_vehicle = None
        self.is_occupied = False
        return vehicle
        
    def to_dict(self) -> dict:
        """Chuyen doi thanh Dictionary de luu vao JSON"""
        data = {
            "slot_id": self.slot_id,
            "slot_type": self.slot_type,
            "category": self.category,
            "zone_name": self.zone_name,
            "is_occupied": self.is_occupied
        }
        if self.current_vehicle:
            data["vehicle_info"] = self.current_vehicle.get_info()
        return data


class ParkingZone:
    """Lop co so dai dien cho mot khu vuc / tang do xe"""
    def __init__(self, zone_name: str, zone_type: str, slot_prefix: str, total_slots: int = 20):
        self.zone_name = zone_name
        self.zone_type = zone_type  # "Outdoor", "MultiStory", "Basement"
        self.slot_prefix = slot_prefix
        self.total_slots = total_slots
        self.slots = {}  # Luu tru cac ParkingSlot thuoc khu nay

    def add_slot(self, slot: ParkingSlot):
        self.slots[slot.slot_id] = slot


class OutdoorYard(ParkingZone):
    """Khu vuc Ngoai San: San mat dat, thong thoang, khong co mai che"""
    def __init__(self, zone_name: str, slot_prefix: str, total_slots: int = 20):
        super().__init__(zone_name, "Outdoor", slot_prefix, total_slots)
        self.is_covered = False


class MultiStoryFloor(ParkingZone):
    """Khu vuc Nha Tang: Cac tang lau, co thang may va mai che bao ve"""
    def __init__(self, zone_name: str, slot_prefix: str, floor_number: int, total_slots: int = 20):
        super().__init__(zone_name, "MultiStory", slot_prefix, total_slots)
        self.floor_number = floor_number
        self.has_elevator = True


class BasementLevel(ParkingZone):
    """Khu vuc Tang Ham: Ham B1, B2, B3 - Uu tien o to & o VIP"""
    def __init__(self, zone_name: str, slot_prefix: str, basement_level: int, total_slots: int = 20):
        super().__init__(zone_name, "Basement", slot_prefix, total_slots)
        self.basement_level = basement_level
        self.max_height_meters = 2.2
