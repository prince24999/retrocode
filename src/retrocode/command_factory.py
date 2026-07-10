# src/retrocode/command_factory.py
import platform
import subprocess
import os

class CommandFactory:
    @staticmethod
    def get_os():
        """Tự động phát hiện OS hiện tại."""
        return platform.system().lower() # Trả về 'windows', 'linux', 'darwin' (macOS)

    @staticmethod
    def execute(command_string: str, app) -> int:
        try:
            result = subprocess.run(
                command_string, 
                shell=True, 
                stdout=subprocess.PIPE, 
                stderr=subprocess.PIPE,
                text=True
            )
            if result.returncode != 0:
                # Bắn lỗi lên thông báo Textual
                app.notify(f"Lệnh lỗi: {result.stderr.strip()}", severity="error", title="Command Error")
            return 0 if result.returncode == 0 else 1
        except Exception as e:
            app.notify(f"Exception: {str(e)}", severity="error", title="System Error")
            return 1

    @classmethod
    def run_action(cls, action: str, target: str, app) -> int:
        """
        Action: 'mkdir' hoặc 'touch'
        Tự động chọn lệnh phù hợp với OS hiện tại.
        """
        os_type = cls.get_os()
        
        # Mapping lệnh thông minh
        if os_type == "windows":
            cmd = f"mkdir {target}" if action == "mkdir" else f"type nul > {target}"
        else: # Linux/Mac
            cmd = f"mkdir -p {target}" if action == "mkdir" else f"touch {target}"
            
        return cls.execute(cmd, app)