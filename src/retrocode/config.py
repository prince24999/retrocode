# src/retrocode/config.py
import platform
import os

# Current Operating System: 'windows', 'linux', 'darwin' (macOS)
OS_TYPE = platform.system().lower()

# Auto-configure default BASE_DIR based on OS when running Locally
if OS_TYPE == "windows":
    BASE_DIR = os.path.abspath("C:\\")  # Root C drive on Windows
else:
    BASE_DIR = "/"  # Root directory on Linux and macOS

# Current directory of the application (changes dynamically during navigation)
CURRENT_DIR = BASE_DIR

# Full path to the currently open file in the editor
CURRENT_FILE_OPEN = None

# Current root folder for LSP indexing (set by user)
CURRENT_ROOT_FOLDER_LSP = None

# --- CURRENT STATE VARIABLES (ENVIRONMENT CONNECTION STATUS) ---
# False: Running Locally | True: Connected Remotely via SSH
REMOTE_CONNECTED = False

# Log file path
LOG_FILE = os.path.join(os.getcwd(), "log.txt")

# Git credentials path
GIT_CREDS_PATH = os.path.expanduser("~/.retrocode_git.json")

# Gemini config path
GEMINI_CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "retrocode_gemini.json")
