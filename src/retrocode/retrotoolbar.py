# src/retrocode/retrotoolbar.py
from textual.widgets import Static
from textual.containers import Horizontal
from rich.text import Text


class HamburgerIcon(Static):
    can_focus = False

    def render(self) -> str:
        return " ☰ "

    def on_click(self) -> None:
        self.app.notify("Menu sổ xuống đang phát triển!", title="RetroCode")


class ToolbarButton(Static):

    can_focus = True
    """Một widget con đại diện cho một nút trên Toolbar"""

    def __init__(self, label: str, key_name: str, action: str):
        super().__init__()
        self.label = label
        self.key_name = key_name
        self.action_to_run = action  # Tên hàm action trong App

    def render(self) -> Text:
        t = Text()
        t.append(f" {self.key_name} ", style="bold red")
        t.append(f" {self.label}  ", style="black")
        return t

    def on_click(self) -> None:
        # Tự động gọi action của App dựa trên tên hàm đã truyền vào
        # Ví dụ: "retro_paste" -> gọi self.app.action_retro_paste()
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
        /* Khóa chặt độ rộng, ví dụ mỗi nút 12 cột */
        width: 11 !important; 
        height: 1 !important;
        color: white !important;
        margin-left: 1 !important;
    }

    /* Chỉ dùng những cái Textual có: hover và focus */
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
        # Dùng class mới thay vì Static thuần túy
        yield HamburgerIcon(id="hamburger")
        yield ToolbarButton("SSH", "^F1", "ssh")
        yield ToolbarButton("Help", "F1", "ask_ai")
        yield ToolbarButton("Save", "F2", "save")
        yield ToolbarButton("Open", "F3", "open")
        yield ToolbarButton("Copy", "F5", "copy")
        yield ToolbarButton("Paste", "F7", "retro_paste")
        yield ToolbarButton("Quit", "F10", "quit")

    def on_click(self, event) -> None:
        # Nếu bấm vào cái hamburger
        if event.control.id == "hamburger":
            self.app.notify("Menu sổ xuống đang phát triển!", title="RetroCode")
