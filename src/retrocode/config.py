# src/retrocode/config.py
import platform
import os

# Hệ điều hành hiện tại: 'windows', 'linux', 'darwin' (macOS)
OS_TYPE = platform.system().lower()

# Tự động cấu hình thư mục gốc (BASE_DIR) mặc định dựa trên hệ điều hành khi chạy Local
if OS_TYPE == "windows":
    BASE_DIR = os.path.abspath("C:\\")  # Thư mục gốc ổ C trên Windows
else:
    BASE_DIR = "/"  # Thư mục gốc trên Linux và macOS

# Thư mục hiện tại của ứng dụng (sẽ thay đổi linh hoạt khi duyệt file/folder)
CURRENT_DIR = BASE_DIR

# --- BIẾN TRẠNG THÁI HIỆN TẠI (LƯU TRẠNG THÁI MÔI TRƯỜNG KẾT NỐI) ---
# False: Đang chạy Local | True: Đang kết nối Remote thông qua SSH
REMOTE_CONNECTED = False

# Đường dẫn file log
LOG_FILE = os.path.join(os.getcwd(), "log.txt")
