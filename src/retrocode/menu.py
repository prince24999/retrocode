# src/retrocode/menu.py
from textual.screen import ModalScreen
from textual.widgets import OptionList, Input, Static
from textual.containers import Vertical, Horizontal
from textual.app import ComposeResult
from textual.events import Click
from retrocode import config
from retrocode.command_factory import CommandFactory
from retrocode.small_button import SmallButton
import posixpath, os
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

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        option = event.option.prompt

        if option == "Quit":
            self.app.exit()

        elif option in ["New Folder", "New File"]:
            # Đóng menu trước, rồi schedule coroutine mở dialog trên main loop
            self.dismiss()
            # Tạo task để chạy trên event loop chính (không dùng run_worker)
            asyncio.create_task(self._open_dialog_after_close(option))

        elif option == "Switch Local/SSH":
            self.app.notify("Đang chuyển đổi...", title="RetroCode")
            self.dismiss()

    async def _open_dialog_after_close(self, option: str):
        """
        Chờ một tick để đảm bảo menu đã đóng, rồi mở dialog bằng push_screen_wait
        trên event loop chính. Điều này tránh modal stack bị lệch khi dùng Enter.
        """
        # Nhường event loop để menu thực sự đóng
        await asyncio.sleep(0)
        await self.show_input_dialog(option)

    async def show_input_dialog(self, option: str):
        # Dùng root cố định của explorer, không dùng đường dẫn đang chọn.
        base_path = config.CURRENT_DIR
        self.app.notify(f"Đang tạo {option} tại {base_path}", title="RetroCode")
        try:
            # push_screen_wait phải chạy trên main loop — ở đây đảm bảo bằng create_task + sleep(0)
            result = await self.app.push_screen_wait(InputDialog(f"{option} Name"))

            if result:
                path_mod = posixpath if getattr(self.app, "remote_connected", False) else os.path
                target_path = path_mod.join(base_path, result)

                action = "mkdir" if option == "New Folder" else "touch"
                status = CommandFactory.run_action(action, target_path, self.app)

                if status == 0:
                    self.app.notify(f"Đã tạo tại {base_path}")
                    # truyền target_path để reload node cha cụ thể nếu cần
                    await self.app.refresh_and_restore_explorer(target_path)
                else:
                    self.app.notify("Lỗi tạo file!", severity="error")
        except Exception:
            # Không re-raise để tránh làm rối modal stack; có thể log nếu cần
            pass

    # --- TÍNH NĂNG MỚI ĐÃ ĐƯỢC THÊM LẠI ---

    def on_click(self, event: Click) -> None:
        """Đóng menu khi click ra ngoài vùng menu."""
        option_list = self.query_one("#main_menu", OptionList)
        if not option_list.region.contains(event.x, event.y):
            self.dismiss()
