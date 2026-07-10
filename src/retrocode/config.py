# src/retrocode/config.py
import platform

# Thông tin này chỉ cần xác định 1 lần khi khởi động
CURRENT_DIR = ""  # Thư mục hiện tại của ứng dụng
BASE_DIR = "/"  # Thư mục cơ sở, tạm thời là linux, cần phải cập nhật thêm cho các hệ điều hành khác nhau (Windows, Linux, macOS)
OS_TYPE = platform.system().lower()  # 'windows', 'linux', 'darwin' (macOS)
