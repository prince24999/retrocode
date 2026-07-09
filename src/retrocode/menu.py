from textual.screen import ModalScreen
from textual.widgets import OptionList, Input, Button, Static
from textual.containers import Vertical, Horizontal
from textual.app import ComposeResult
from textual.events import Key, Click

class InputDialog(ModalScreen):
    """Dialog nhập tên (New Folder/New File)."""
    
    def __init__(self, title: str):
        super().__init__()
        self.title = title

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(self.title, id="dialog_title")
            yield Input(placeholder="Nhập tên...", id="name_input")
            with Horizontal():
                yield Button("OK", id="ok_btn", variant="primary")
                yield Button("Cancel", id="cancel_btn")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "ok_btn":
            val = self.query_one("#name_input", Input).value
            self.dismiss(val)
        else:
            self.dismiss(None)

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
            self.run_worker(self.show_input_dialog(option))
                
        elif option == "Switch Local/SSH":
            self.app.notify("Đang chuyển đổi...", title="RetroCode")
            self.dismiss()

    async def show_input_dialog(self, option: str):
        """Hàm helper để chạy trong worker."""
        # Bây giờ lệnh await này đã chạy bên trong một worker hợp lệ
        result = await self.app.push_screen_wait(InputDialog(f"{option} Name"))
        
        if result:
            self.app.notify(f"Đã tạo {option}: {result}", title="RetroCode")
            self.dismiss() # Đóng menu sau khi xong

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