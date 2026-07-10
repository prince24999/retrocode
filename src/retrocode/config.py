# src/retrocode/config.py
import platform

# Thông tin này chỉ cần xác định 1 lần khi khởi động
CURRENT_DIR = ""  # Thư mục hiện tại của ứng dụng
OS_TYPE = platform.system().lower()  # 'windows', 'linux', 'darwin' (macOS)
