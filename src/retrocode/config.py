# src/retrocode/config.py
import platform

# Thông tin này chỉ cần xác định 1 lần khi khởi động
OS_TYPE = platform.system() # 'Windows', 'Darwin' (macOS), 'Linux'