# src/retrocode/menu.py
from textual.screen import ModalScreen
from textual.widgets import OptionList, Input, Static
from textual.containers import Vertical, Horizontal
from textual.app import ComposeResult
from textual.events import Click
from retrocode.small_button import SmallButton
import asyncio


class InputDialog(ModalScreen):
    """Input dialog for creating new files/folders using SmallButton."""

    CSS = """
    InputDialog {
        align: center middle;
    }

    InputDialog > Vertical {
        width: 50;
        height: 11;
        border: solid green;
        background: $surface;
        padding: 1 2;
    }

    #dialog_title {
        text-align: center;
        text-style: bold;
        margin-bottom: 1;
    }

    #name_input {
        margin-bottom: 1;
    }

    #ok_btn {
        width: 50%;
        height: auto;
        margin: 0;
    }
    #cancel_btn {
        width: 50%;
        height: auto;
        margin-left: 1;
    }

    """

    def __init__(self, title: str = "Enter Name"):
        super().__init__()
        self.title = title

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(self.title, id="dialog_title")
            yield Input(placeholder="Enter name...", id="name_input")
            yield Horizontal(
                SmallButton("OK", variant="primary", id="ok_btn"),
                SmallButton("Cancel", variant="default", id="cancel_btn"),
            )

    # 1. Thêm Bindings để bắt phím ESC
    BINDINGS = [
        ("escape", "cancel_dialog", "Cancel")
    ]
    # 2. Định nghĩa action xử lý khi bấm ESC (trả về None tương tự nút Cancel)
    def action_cancel_dialog(self) -> None:
        """Đóng dialog khi nhấn ESC."""
        self.dismiss(None)

    def on_key(self, event) -> None:
        """Chặn phím tắt của App trôi lên, nhưng cho phép phím của Dialog và nhập liệu hoạt động."""
        
        # 1. Nếu là phím nằm trong BINDINGS của Dialog (như escape) -> Cho qua luôn
        if event.key in self._bindings.key_to_bindings:
            return
            
        # 2. Danh sách các phím chức năng/hệ thống bắt buộc phải thả ra cho ô Input xử lý
        allowed_keys = {
            "enter", "return",          # Phím Enter để submit form
            "backspace", "delete",      # Phím xóa chữ
            "left", "right",            # Phím di chuyển con trỏ trong ô nhập liệu
            "home", "end",              # Phím nhảy về đầu/cuối dòng text
            "tab", "shift+tab"          # Phím chuyển focus giữa Input và Button
        }
        if event.key in allowed_keys:
            return
            
        # 3. Nếu là phím gõ ký tự bình thường (Textual ký hiệu là "char:a", "char:1"...) -> Cho qua để gõ chữ
        if event.key.startswith("char:"):
            return

        # Còn lại (F1 -> F12, Ctrl+..., Alt+... từ tầng App cha) -> Khóa chết tại đây!
        event.stop()
        event.prevent_default()

    def on_mount(self) -> None:
        """Focus input khi dialog hiện để Enter gửi Input.Submitted."""
        try:
            self.query_one("#name_input", Input).focus()
        except Exception:
            pass

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Khi Enter trong Input: trigger hành vi của nút OK (đi qua pipeline button)."""
        try:
            ok_btn = self.query_one("#ok_btn", SmallButton)
            # Gọi press() để kích hoạt luồng xử lý button
            ok_btn.press()
        except Exception:
            # Fallback: nếu không tìm được button thì dismiss trực tiếp
            val = self.query_one("#name_input", Input).value
            self.dismiss(val)

    # Xử lý sự kiện từ SmallButton
    def on_small_button_pressed(self, event: SmallButton.Pressed) -> None:
        button_id = event.button.id
        if button_id == "ok_btn":
            val = self.query_one("#name_input", Input).value
            self.dismiss(val)
        elif button_id == "cancel_btn":
            self.dismiss(None)


class HamburgerMenu(ModalScreen):
    """Menu chính."""

    def compose(self):
        yield OptionList(
            "Switch Local/SSH",
            "New Folder",
            "New File",
            "Quit",
            id="main_menu",
        )

    # 1. Thêm Bindings riêng cho Menu để bắt phím F12 và ESC
    BINDINGS = [
        ("f12", "close_menu", "Close"),
        ("escape", "close_menu", "Close"),
    ]

    # 2. Thêm action xử lý đóng menu khi bấm phím tắt
    def action_close_menu(self) -> None:
        """Đóng menu khi nhấn F12 hoặc ESC."""
        self.dismiss(None)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        option = event.option.prompt

        if option == "Quit":
            self.app.exit()
        elif option in ["New Folder", "New File", "Switch Local/SSH"]:
            # Trả hành động được chọn về cho màn hình gọi nó (App) và đóng menu
            self.dismiss(option)

    # --- TÍNH NĂNG MỚI ĐÃ ĐƯỢC THÊM LẠI ---

    def on_click(self, event: Click) -> None:
        """Đóng menu khi click ra ngoài vùng menu."""
        option_list = self.query_one("#main_menu", OptionList)
        if not option_list.region.contains(event.x, event.y):
            self.dismiss()

    def on_key(self, event) -> None:
        """Chỉ cho phép phím của Dialog và các phím điều hướng hệ thống hoạt động, 
        còn lại chặn đứng không cho trôi về App."""
        
        # Danh sách các phím hệ thống bắt buộc phải thả ra cho Widget con xử lý
        allowed_keys = {
            "up", "down", "enter"
        }
        
        # 1. Nếu là phím nằm trong BINDINGS của Dialog (ESC, F12...) -> Cho qua
        if event.key in self._bindings.key_to_bindings:
            return
            
        # 2. Nếu là các phím điều hướng hệ thống ở trên -> Cho qua
        if event.key in allowed_keys:
            return
            
        # 3. Nếu người dùng đang gõ chữ/số thông thường (Textual ký hiệu là "char:...") -> Cho qua
        if event.key.startswith("char:"):
            return

        # Còn lại (F1->F10, Ctrl+..., Alt+... của tầng App) -> Khóa chết tại đây!
        event.stop()
        event.prevent_default()