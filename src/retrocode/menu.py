from textual.screen import ModalScreen
from textual.widgets import OptionList, Input, Static
from textual.containers import Vertical, Horizontal
from textual.app import ComposeResult
from textual.events import Key, Click
from retrocode.small_button import SmallButton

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
            
    def on_key(self, event: Key) -> None:
        if event.key == "enter":
            val = self.query_one("#name_input", Input).value
            self.dismiss(val)
        elif event.key == "escape":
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