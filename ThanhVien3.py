
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import re
import string
import tempfile
import unittest
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Any


# Ví dụ định dạng biển số: 41A-872.51, 51F-123.45
LICENSE_PLATE_PATTERN = re.compile(r"^\d{2}[A-Z]-\d{3}\.\d{2}$")


def validate_license_plate(plate: str) -> bool:
    """Trả về True nếu biển số đúng định dạng XXA-XXX.XX."""
    if not isinstance(plate, str):
        return False
    return bool(LICENSE_PLATE_PATTERN.fullmatch(plate.strip().upper()))


class Vehicle:
    """Lớp cha phương tiện, định nghĩa phương thức tính phí chung."""

    def __init__(self, license_plate: str, hourly_rate: int):
        self.license_plate = license_plate
        self.hourly_rate = hourly_rate

    def calculate_fee(self, entry_time: datetime, exit_time: datetime) -> int:
        """
        Tính phí theo giờ, làm tròn lên.
        Thời gian gửi dưới hoặc bằng 1 giờ được tính tối thiểu 1 giờ.
        """
        if exit_time < entry_time:
            raise ValueError("Giờ ra không thể nhỏ hơn giờ vào.")

        total_seconds = (exit_time - entry_time).total_seconds()
        parked_hours = max(1, math.ceil(total_seconds / 3600))
        return parked_hours * self.hourly_rate


class Motorbike(Vehicle):
    """Xe máy: đơn giá mẫu 5.000 đồng/giờ."""

    def __init__(self, license_plate: str):
        super().__init__(license_plate, hourly_rate=5000)


class Car(Vehicle):
    """Ô tô: đơn giá mẫu 20.000 đồng/giờ."""

    def __init__(self, license_plate: str):
        super().__init__(license_plate, hourly_rate=20000)


class Truck(Vehicle):
    """Xe tải: đơn giá mẫu 30.000 đồng/giờ."""

    def __init__(self, license_plate: str):
        super().__init__(license_plate, hourly_rate=30000)


VEHICLE_TYPES = {
    "motorbike": Motorbike,
    "car": Car,
    "truck": Truck,
}


class ParkingManager:
    """
    Lớp quản lý nghiệp vụ bãi xe.

    Cấu trúc dữ liệu trong thư mục data_dir:
      - parking_records.json: toàn bộ lịch sử vé/giao dịch.
      - monthly_passes.json: danh sách biển số có vé tháng.
      - parking_slots.json: danh sách xe đang ở trong bãi.
    """

    def __init__(self, data_dir: str | Path = "data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.records_file = self.data_dir / "parking_records.json"
        self.monthly_passes_file = self.data_dir / "monthly_passes.json"
        self.active_file = self.data_dir / "parking_slots.json"

        self.records = self._load_json(self.records_file, [])
        self.monthly_passes = self._load_json(self.monthly_passes_file, [])
        self.active_vehicles = self._load_json(self.active_file, [])

        if not isinstance(self.records, list):
            raise ValueError("parking_records.json phải chứa một danh sách JSON.")
        if not isinstance(self.active_vehicles, list):
            raise ValueError("parking_slots.json phải chứa một danh sách JSON.")

    @staticmethod
    def _load_json(file_path: Path, default: Any) -> Any:
        """Đọc JSON; trả về dữ liệu mặc định nếu file chưa tồn tại."""
        if not file_path.exists():
            return default

        try:
            with file_path.open("r", encoding="utf-8-sig") as file:
                return json.load(file)
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"Dữ liệu JSON trong {file_path.name} không hợp lệ: {exc}"
            ) from exc
        except OSError as exc:
            raise RuntimeError(f"Không thể đọc {file_path}: {exc}") from exc

    @staticmethod
    def _save_json(file_path: Path, data: Any) -> None:
        """Lưu JSON an toàn thông qua file tạm."""
        file_path.parent.mkdir(parents=True, exist_ok=True)
        temp_file = file_path.with_suffix(file_path.suffix + ".tmp")

        try:
            with temp_file.open("w", encoding="utf-8") as file:
                json.dump(data, file, ensure_ascii=False, indent=4)
            temp_file.replace(file_path)
        except OSError as exc:
            raise RuntimeError(f"Không thể lưu {file_path}: {exc}") from exc

    def _save_all(self) -> None:
        self._save_json(self.records_file, self.records)
        self._save_json(self.active_file, self.active_vehicles)

    def _has_monthly_pass(self, plate: str) -> bool:
        """
        Kiểm tra vé tháng.
        Hỗ trợ JSON dạng list chuỗi, list object hoặc dict có key 'plates'.
        """
        normalized_plate = plate.strip().upper()

        if isinstance(self.monthly_passes, dict):
            if normalized_plate in self.monthly_passes:
                return True
            entries = self.monthly_passes.get("plates", [])
        else:
            entries = self.monthly_passes

        if not isinstance(entries, list):
            return False

        for item in entries:
            if isinstance(item, str):
                if item.strip().upper() == normalized_plate:
                    return True

            elif isinstance(item, dict):
                item_plate = (
                    item.get("license_plate")
                    or item.get("plate")
                    or item.get("bien_so")
                )
                if not item_plate or str(item_plate).strip().upper() != normalized_plate:
                    continue

                expiry = item.get("end_date") or item.get("expiry_date")
                if expiry:
                    try:
                        return date.fromisoformat(str(expiry)[:10]) >= date.today()
                    except ValueError:
                        return False

                return item.get("active", True) is not False

        return False

    def _generate_ticket_id(self) -> str:
        """Sinh mã vé ngẫu nhiên TK-xxxxx, bảo đảm không trùng mã đã lưu."""
        existing_ids = {
            str(record.get("ticket_id"))
            for record in self.records
            if record.get("ticket_id")
        }

        for _ in range(200):
            digits = "".join(random.choices(string.digits, k=5))
            ticket_id = f"TK-{digits}"
            if ticket_id not in existing_ids:
                return ticket_id

        raise RuntimeError("Không thể tạo mã vé duy nhất. Vui lòng thử lại.")

    def check_in(
        self,
        license_plate: str,
        vehicle_type: str,
        entry_time: datetime | None = None,
    ) -> dict:
        """Xe vào bãi: kiểm tra dữ liệu, tạo vé và lưu giờ vào."""
        if not isinstance(license_plate, str):
            raise ValueError("Biển số xe phải là chuỗi ký tự.")

        plate = license_plate.strip().upper()
        if not validate_license_plate(plate):
            raise ValueError(
                "Biển số không đúng định dạng. Ví dụ hợp lệ: 41A-872.51."
            )

        if not isinstance(vehicle_type, str):
            raise ValueError("Loại xe không hợp lệ.")

        vehicle_key = vehicle_type.strip().lower()
        vehicle_class = VEHICLE_TYPES.get(vehicle_key)
        if vehicle_class is None:
            raise ValueError("Loại xe phải là motorbike, car hoặc truck.")

        already_inside = any(
            item.get("license_plate") == plate
            for item in self.active_vehicles
        )
        if already_inside:
            raise ValueError(f"Xe {plate} hiện đang ở trong bãi.")

        current_time = entry_time or datetime.now()
        if not isinstance(current_time, datetime):
            raise ValueError("entry_time phải là đối tượng datetime.")

        vehicle = vehicle_class(plate)
        ticket = {
            "ticket_id": self._generate_ticket_id(),
            "license_plate": plate,
            "vehicle_type": vehicle_key,
            "entry_time": current_time.isoformat(timespec="seconds"),
            "exit_time": None,
            "parked_hours": None,
            "hourly_rate": vehicle.hourly_rate,
            "is_monthly_pass": self._has_monthly_pass(plate),
            "fee": None,
            "status": "PARKING",
        }

        self.active_vehicles.append(ticket.copy())
        self.records.append(ticket.copy())
        self._save_all()
        return ticket.copy()

    def check_out(
        self,
        ticket_id: str,
        exit_time: datetime | None = None,
    ) -> dict:
        """Xe ra bãi: tính giờ gửi, tính phí hoặc miễn phí vé tháng."""
        active_ticket = next(
            (
                item for item in self.active_vehicles
                if item.get("ticket_id") == ticket_id
            ),
            None,
        )

        if active_ticket is None:
            raise ValueError(f"Không tìm thấy vé đang gửi: {ticket_id}")

        current_time = exit_time or datetime.now()
        if not isinstance(current_time, datetime):
            raise ValueError("exit_time phải là đối tượng datetime.")

        entry_time = datetime.fromisoformat(active_ticket["entry_time"])
        if current_time < entry_time:
            raise ValueError("Giờ ra không thể nhỏ hơn giờ vào.")

        vehicle_class = VEHICLE_TYPES[active_ticket["vehicle_type"]]
        vehicle = vehicle_class(active_ticket["license_plate"])

        total_seconds = (current_time - entry_time).total_seconds()
        parked_hours = max(1, math.ceil(total_seconds / 3600))

        has_monthly_pass = self._has_monthly_pass(
            active_ticket["license_plate"]
        )
        fee = 0 if has_monthly_pass else vehicle.calculate_fee(
            entry_time, current_time
        )

        active_ticket.update({
            "exit_time": current_time.isoformat(timespec="seconds"),
            "parked_hours": parked_hours,
            "is_monthly_pass": has_monthly_pass,
            "fee": fee,
            "status": "MONTHLY_FREE" if has_monthly_pass else "PAID",
        })

        for record in self.records:
            if record.get("ticket_id") == ticket_id:
                record.update(active_ticket)
                break

        self.active_vehicles = [
            item for item in self.active_vehicles
            if item.get("ticket_id") != ticket_id
        ]

        self._save_all()
        return active_ticket.copy()

    def export_shift_report(
        self,
        output_file: str | Path | None = None,
        report_date: date | None = None,
    ) -> Path:
        """
        Xuất báo cáo CSV gồm:
        PHẦN 1: Doanh thu thực thu trong ngày.
        PHẦN 2: Danh sách xe đang tồn bãi chưa thanh toán.

        Dùng utf-8-sig (UTF-8 with BOM) để Excel đọc đúng tiếng Việt.
        """
        selected_date = report_date or date.today()
        if output_file is None:
            output_path = self.data_dir / (
                f"shift_report_{selected_date.isoformat()}.csv"
            )
        else:
            output_path = Path(output_file)

        output_path.parent.mkdir(parents=True, exist_ok=True)

        paid_today = []
        for record in self.records:
            if record.get("status") != "PAID" or not record.get("exit_time"):
                continue

            try:
                checkout_date = datetime.fromisoformat(
                    record["exit_time"]
                ).date()
            except (TypeError, ValueError):
                continue

            if checkout_date == selected_date:
                paid_today.append(record)

        total_revenue = sum(int(item.get("fee") or 0) for item in paid_today)

        try:
            with output_path.open(
                "w", newline="", encoding="utf-8-sig"
            ) as csv_file:
                writer = csv.writer(csv_file)

                writer.writerow(["BÁO CÁO CA TRỰC BÃI XE"])
                writer.writerow([
                    "Ngày báo cáo",
                    selected_date.strftime("%d/%m/%Y"),
                ])
                writer.writerow([])

                writer.writerow(["PHẦN 1 - DOANH THU THỰC THU TRONG NGÀY"])
                writer.writerow([
                    "Mã vé", "Biển số", "Loại xe", "Giờ vào",
                    "Giờ ra", "Số giờ gửi", "Số tiền (VNĐ)",
                ])

                for item in paid_today:
                    writer.writerow([
                        item.get("ticket_id", ""),
                        item.get("license_plate", ""),
                        item.get("vehicle_type", ""),
                        item.get("entry_time", ""),
                        item.get("exit_time", ""),
                        item.get("parked_hours", ""),
                        item.get("fee", 0),
                    ])

                writer.writerow([
                    "TỔNG DOANH THU", "", "", "", "", "", total_revenue
                ])
                writer.writerow([])

                writer.writerow([
                    "PHẦN 2 - DANH SÁCH XE ĐANG TỒN BÃI CHƯA THANH TOÁN"
                ])
                writer.writerow([
                    "Mã vé", "Biển số", "Loại xe", "Giờ vào",
                    "Vé tháng", "Trạng thái",
                ])

                for item in self.active_vehicles:
                    writer.writerow([
                        item.get("ticket_id", ""),
                        item.get("license_plate", ""),
                        item.get("vehicle_type", ""),
                        item.get("entry_time", ""),
                        "Có" if item.get("is_monthly_pass") else "Không",
                        "Đang gửi - chưa checkout",
                    ])

        except OSError as exc:
            raise RuntimeError(
                f"Không thể xuất báo cáo CSV tại {output_path}: {exc}"
            ) from exc

        return output_path


# ---------------------------------------------------------------------
# KIỂM THỬ BƯỚC ĐẦU – chạy bằng: python ThanhVien3_ParkingManager.py --test
# ---------------------------------------------------------------------

class ParkingManagerTests(unittest.TestCase):

    def test_regex_license_plate(self):
        self.assertTrue(validate_license_plate("41A-872.51"))
        self.assertTrue(validate_license_plate("51F-123.45"))
        self.assertFalse(validate_license_plate("41A87251"))
        self.assertFalse(validate_license_plate("ABC-123.45"))

    def test_vehicle_fee_calculation(self):
        car = Car("41A-872.51")
        start = datetime(2026, 12, 12, 8, 0)
        end = start + timedelta(minutes=61)
        self.assertEqual(car.calculate_fee(start, end), 40000)

    def test_checkin_checkout_monthly_pass(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            (data_dir / "monthly_passes.json").write_text(
                json.dumps(["41A-872.51"]), encoding="utf-8"
            )

            manager = ParkingManager(data_dir)
            start = datetime(2026, 12, 12, 8, 0)
            ticket = manager.check_in("41A-872.51", "car", start)

            self.assertRegex(ticket["ticket_id"], r"^TK-\d{5}$")

            result = manager.check_out(
                ticket["ticket_id"], start + timedelta(hours=2)
            )
            self.assertEqual(result["fee"], 0)
            self.assertEqual(result["status"], "MONTHLY_FREE")

    def test_csv_utf8_bom(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = ParkingManager(temp_dir)
            report = manager.export_shift_report()
            self.assertTrue(report.read_bytes().startswith(b"\xef\xbb\xbf"))


def run_tests():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(
        ParkingManagerTests
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Module nghiệp vụ bãi xe – Thành viên 3"
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Chạy các ca kiểm thử bước đầu.",
    )
    args = parser.parse_args()

    if args.test:
        raise SystemExit(run_tests())
    else:
        print("Module ParkingManager – Thành viên 3")
        print("Chạy kiểm thử bằng lệnh: python ThanhVien3_ParkingManager.py --test")
        print("Hoặc import ParkingManager vào chương trình chính của nhóm.")
