# src/retrocode/menu.py
from textual.screen import ModalScreen
from textual.widgets import OptionList, Input, Static
from textual.containers import Vertical, Horizontal
from textual.app import ComposeResult
from textual.events import Key, Click
from retrocode import config
from retrocode.command_factory import CommandFactory
from retrocode.small_button import SmallButton
import posixpath, os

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
                # Thay thế Button chuẩn bằng SmallButton
                SmallButton("OK", variant="primary", id="ok_btn"),
                SmallButton("Cancel", variant="default", id="cancel_btn")
            )

    # Xử lý sự kiện từ SmallButton
    def on_small_button_pressed(self, event: SmallButton.Pressed) -> None:
        button_id = event.button.id
        if button_id == "ok_btn":
            val = self.query_one("#name_input", Input).value
            self.dismiss(val)
        elif button_id == "cancel_btn":
            self.dismiss(None)

    # def on_key(self, event: Key) -> None:
    #     if event.key == "enter":
    #         # val = self.query_one("#name_input", Input).value
    #         # self.dismiss(val)
    #         # Giả lập hành vi nhấn nút OK
    #         ok_btn = self.query_one("#ok_btn", SmallButton)
    #         self.post_message(SmallButton.Pressed(ok_btn))
    #     elif event.key == "escape":
    #         self.dismiss(None)


class HamburgerMenu(ModalScreen):
    """Menu chính."""

    def compose(self):
        yield OptionList(
            "Switch Local/SSH",
            "New Folder",
            "New File",
            "Quit",
            id="main_menu"
        )

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        option = event.option.prompt

        if option == "Quit":
            self.app.exit()

        elif option in ["New Folder", "New File"]:
            # DÙNG RUN_WORKER ĐỂ TRÁNH LỖI NOACTIVEWORKER
            #self.dismiss()
            self.run_worker(self.show_input_dialog(option))

        elif option == "Switch Local/SSH":
            self.app.notify("Đang chuyển đổi...", title="RetroCode")
            self.dismiss()

    async def show_input_dialog(self, option: str):
        # Dùng root cố định của explorer, không dùng đường dẫn đang chọn.
        base_path = config.CURRENT_DIR
        self.app.notify(f"Đang tạo {option} tại {base_path}", title="RetroCode")
        try:
            result = await self.app.push_screen_wait(InputDialog(f"{option} Name"))
            
            if result:
                
                path_mod = posixpath if self.app.remote_connected else os.path
                target_path = path_mod.join(base_path, result)
                
                action = "mkdir" if option == "New Folder" else "touch"
                status = CommandFactory.run_action(action, target_path, self.app)
                
                if status == 0:
                    self.app.notify(f"Đã tạo tại {base_path}")
                    await self.app.refresh_and_restore_explorer()
                else:
                    self.app.notify("Lỗi tạo file!", severity="error")
        finally:
            self.dismiss()

    # --- TÍNH NĂNG MỚI ĐÃ ĐƯỢC THÊM LẠI ---

    def on_key(self, event: Key) -> None:
        """Đóng menu khi nhấn ESC."""
        if event.key == "escape":
            self.dismiss()

    def on_click(self, event: Click) -> None:
        """Đóng menu khi click ra ngoài vùng menu."""
        # Kiểm tra xem click có nằm trong vùng của OptionList không
        option_list = self.query_one("#main_menu", OptionList)
        if not option_list.region.contains(event.x, event.y):
            self.dismiss()


