# src/retrocode/retrotoolbar.py
from textual.widgets import Static
from textual.containers import Horizontal
from rich.text import Text


class HamburgerIcon(Static):
    can_focus = False

    def render(self) -> str:
        return " >> "

    def on_click(self) -> None:
        self.app.action_toggle_menu()


class ToolbarButton(Static):
    """A child widget representing a button on the Toolbar"""

    can_focus = False

    def __init__(self, label: str, key_name: str, action: str):
        super().__init__()
        self.label = label
        self.key_name = key_name
        self.action_to_run = action  # App action function name

    def render(self) -> Text:
        t = Text()
        t.append(f" {self.key_name} ", style="bold red")
        t.append(f" {self.label}  ", style="black")
        return t

    def on_click(self) -> None:
        # Automatically call App action based on passed function name
        # Example: "retro_paste" -> calls self.app.action_retro_paste()
        method_name = f"action_{self.action_to_run}"
        if hasattr(self.app, method_name):
            getattr(self.app, method_name)()


class RetroToolbar(Horizontal):
    can_focus = False
    DEFAULT_CSS = """
    RetroToolbar {
        dock: top !important;
        width: 100% !important;
        height: 1 !important;
        background: #CCCCCC !important; 
        color: white !important;
        content-align: left top !important; 
        overflow: hidden !important;
    }

    ToolbarButton {
        /* Fix width, e.g., 11 columns per button */
        width: 11 !important; 
        height: 1 !important;
        color: white !important;
        margin-left: 1 !important;
    }

    /* Standard Textual states: hover and focus */
    ToolbarButton:hover, ToolbarButton:focus {
        background: yellow !important;
        color: black !important;

    }

    #hamburger {
        width: 4 !important;
        background: #CCCCCC !important; 
        color: black !important;

    }
    #hamburger:hover, #hamburger:focus {
        background: yellow !important;
        color: black !important;

    }
    """

    def compose(self):
        # Use new class instead of pure Static
        yield HamburgerIcon(id="hamburger")
        
        yield ToolbarButton("Help", "F1", "ask_ai")
        yield ToolbarButton("Save", "F2", "save")
        yield ToolbarButton("Open", "F3", "open_explorer")
        yield ToolbarButton("Copy", "F5", "copy")
        yield ToolbarButton("Paste", "F7", "retro_paste")
        yield ToolbarButton("Quit", "F10", "quit")
        yield ToolbarButton("SSH", "^F11", "ssh")
        yield ToolbarButton("Menu", "F12", "toggle_menu")
