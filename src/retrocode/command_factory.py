# src/retrocode/command_factory.py

class CommandFactory:
    # Cấu trúc: [OS][Shell] -> Map hành động
    COMMANDS = {
        "linux": {
            "bash": {"mkdir": "mkdir -p", "touch": "touch"},
            "zsh":  {"mkdir": "mkdir -p", "touch": "touch"},
        },
        "macos": {
            "bash": {"mkdir": "mkdir -p", "touch": "touch"},
            "zsh":  {"mkdir": "mkdir -p", "touch": "touch"},
        },
        "windows": {
            "powershell": {"mkdir": "New-Item -ItemType Directory -Path", "touch": "New-Item -Path"},
            "cmd":        {"mkdir": "mkdir", "touch": "type nul >"},
        }
    }

    @classmethod
    def get_cmd(cls, os_name, shell_name, action, target):
        try:
            cmd_base = cls.COMMANDS[os_name.lower()][shell_name.lower()][action]
            return f"{cmd_base} '{target}'"
        except KeyError:
            # Fallback mặc định nếu không tìm thấy
            return f"mkdir '{target}'" if action == "mkdir" else f"touch '{target}'"