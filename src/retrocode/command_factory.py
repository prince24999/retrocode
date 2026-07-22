import platform
import subprocess
import os
import shlex
from retrocode.connect import run_ssh
from retrocode.utils import log_to_file

class CommandFactory:
    @staticmethod
    def get_os():
        """Auto-detect current OS."""
        return platform.system().lower() # Returns 'windows', 'linux', 'darwin' (macOS)

    @staticmethod
    def execute(command_string: str, app) -> int:
        try:
            if getattr(app, "remote_connected", False):
                # Execute on remote SSH
                result = run_ssh(
                    app.remote_host,
                    app.remote_user,
                    app.remote_pwd,
                    command_string
                )
            else:
                # Execute locally
                result = subprocess.run(
                    command_string, 
                    shell=True, 
                    stdout=subprocess.PIPE, 
                    stderr=subprocess.PIPE,
                    text=True
                )
            
            if result.returncode != 0:
                # Notify on error, filter SSH warnings (Permanently added...)
                raw_error = result.stderr.strip() if hasattr(result, "stderr") else "Unknown error"
                error_lines = [line for line in raw_error.split('\n') 
                               if "permanently added" not in line.lower() and "known hosts" not in line.lower()]
                error_output = "\n".join(error_lines).strip() or raw_error
                
                app.notify(f"Command Error: {error_output}", severity="error", title="Command Error", timeout=30)
                log_to_file(f"Command Error: '{command_string}' -> {error_output}")
            return 0 if result.returncode == 0 else 1
        except Exception as e:
            error_msg = str(e)
            app.notify(f"Exception: {error_msg}", severity="error", title="System Error", timeout=30)
            log_to_file(f"System Error: '{command_string}' -> {error_msg}")
            return 1

    @classmethod
    def run_action(cls, action: str, target: str, app) -> int:
        """
        Action: 'mkdir' or 'touch'
        Auto-select appropriate command based on OS and environment (Local/SSH).
        """
        is_remote = getattr(app, "remote_connected", False)
        
        # If remote, always use Linux/POSIX syntax
        if is_remote:
            quoted_target = shlex.quote(target)
            cmd = f"mkdir -p {quoted_target}" if action == "mkdir" else f"touch {quoted_target}"
        else:
            os_type = cls.get_os()
            if os_type == "windows":
                # Windows mkdir handles spaces better with quotes if needed
                cmd = f'mkdir "{target}"' if action == "mkdir" else f'type nul > "{target}"'
            else: # Linux/Mac Local
                quoted_target = shlex.quote(target)
                cmd = f"mkdir -p {quoted_target}" if action == "mkdir" else f"touch {quoted_target}"
            
        return cls.execute(cmd, app)
