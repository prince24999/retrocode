"""Utility functions for RetroCode application."""
import os
import shutil
import subprocess
from datetime import datetime
from textual.app import App

import pyperclip
from retrocode.regextextarea import RegexTextArea
from retrocode import config


def log_to_file(message: str) -> None:
    """Write log to log.txt file."""
    try:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(config.LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{timestamp}] {message}\n")
    except Exception:
        pass


def clear_editor(app: App) -> None:
    """Clear the editor content."""
    try:
        editor = app.query_one("#editor", RegexTextArea)
        editor.load_text("")  
    except Exception as e:
        app.notify(f"Error clearing editor: {e}", title="RetroCode")


def safe_copy(text: str) -> bool:
    """
    Copy text safely, auto-detecting Termux or falling back if X11/Wayland is missing.
    
    Args:
        text: Text to copy to clipboard
        
    Returns:
        bool: True if successful, False otherwise
    """
    # 1. If running locally on Termux
    if "TERMUX_VERSION" in os.environ and shutil.which("termux-clipboard-set"):
        try:
            subprocess.run(["termux-clipboard-set"], input=text, text=True, check=True)
            return True
        except Exception:
            pass
            
    # 2. Running on regular Linux (or SSH with X11)
    try:
        pyperclip.copy(text)
        return True
    except (pyperclip.PyperclipException, FileNotFoundError):
        return False


def safe_paste() -> str:
    """
    Paste text safely, auto-detecting Termux or falling back if X11/Wayland is missing.
    
    Returns:
        str: Pasted text, or empty string if failed
    """
    # 1. If running locally on Termux
    if "TERMUX_VERSION" in os.environ and shutil.which("termux-clipboard-get"):
        try:
            result = subprocess.run(["termux-clipboard-get"], capture_output=True, text=True, check=True)
            return result.stdout
        except Exception:
            pass

    # 2. Running on regular Linux (or SSH with X11)
    try:
        return pyperclip.paste()
    except (pyperclip.PyperclipException, FileNotFoundError):
        return ""
