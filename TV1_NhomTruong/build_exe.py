"""
Script đóng gói ứng dụng Smart Parking System thành file thực thi (.exe)
Sử dụng PyInstaller.
Chạy lệnh: python build_exe.py
"""

import os
import subprocess
import sys

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

def build():
    print("=" * 60)
    print("BẮT ĐẦU ĐÓNG GÓI ỨNG DỤNG SMART PARKING SYSTEM...")
    print("=" * 60)

    # Đảm bảo PyInstaller đã được cài
    try:
        import PyInstaller
    except ImportError:
        print("[Lỗi] Chưa cài PyInstaller. Đang tiến hành cài đặt...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

    dist_base = "dist_release"
    work_base = "build_release"
    app_name = "SmartParkingSystem"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--onedir",
        "--windowed",
        f"--distpath={dist_base}",
        f"--workpath={work_base}",
        f"--name={app_name}",
        "--add-data=data;data",
        "--add-data=config.py;.",
        "--add-data=users.json;.",
        "--add-data=slots_state.json;.",
        "--add-data=monthly_passes.json;.",
        "--add-data=HUONG_DAN_CAI_DAT_VA_SU_DUNG.md;.",
        "--add-data=DANH_SACH_PHIM_TAT.md;.",
        "main.py"
    ]

    print(f"Thực thi lệnh: {' '.join(cmd)}")
    result = subprocess.run(cmd)

    if result.returncode == 0:
        import shutil
        dist_dir = os.path.join(dist_base, app_name)
        data_files = [
            "financial_records.json",
            "slots_state.json",
            "monthly_passes.json",
            "users.json",
            "config.py",
            "HUONG_DAN_CAI_DAT_VA_SU_DUNG.md",
            "DANH_SACH_PHIM_TAT.md",
        ]
        for f in data_files:
            if os.path.exists(f):
                shutil.copy2(f, os.path.join(dist_dir, f))
                print(f"[Đồng bộ] Đã sao chép {f} vào thư mục ứng dụng.")

        # Đồng bộ thư mục data
        dist_data = os.path.join(dist_dir, "data")
        os.makedirs(dist_data, exist_ok=True)
        if os.path.exists("data"):
            for df in os.listdir("data"):
                src_df = os.path.join("data", df)
                if os.path.isfile(src_df):
                    shutil.copy2(src_df, os.path.join(dist_data, df))
                    print(f"[Đồng bộ data] Đã sao chép data/{df}")

        # Đồng bộ sang cả thư mục dist gốc nếu có
        try:
            legacy_dist = os.path.join("dist", app_name)
            os.makedirs(legacy_dist, exist_ok=True)
            shutil.copytree(dist_dir, legacy_dist, dirs_exist_ok=True)
            print(f"[Đồng bộ] Đã sao chép sang {legacy_dist}")
        except Exception as e:
            print(f"[Lưu ý] Không thể ghi đè dist/{app_name} (có thể đang mở): {e}")

        # Tạo file nén .zip sẵn sàng gửi cho người khác
        zip_output = "SmartParkingSystem_Release"
        print("\n[Nén file] Đang tạo file zip để gửi cho người khác test...")
        shutil.make_archive(zip_output, 'zip', root_dir=dist_base, base_dir=app_name)
        print(f"[Nén file] Đã tạo thành công file: {zip_output}.zip")

        print("\n" + "=" * 60)
        print("ĐÓNG GÓI THÀNH CÔNG 100%!")
        print(f"1. Thư mục chạy trực tiếp: {dist_dir}/{app_name}.exe")
        print(f"2. File nén gửi người khác test: {os.path.abspath(zip_output + '.zip')}")
        print("=" * 60)
    else:
        print("\n[Lỗi] Đóng gói thất bại! Mã lỗi:", result.returncode)

if __name__ == "__main__":
    build()
