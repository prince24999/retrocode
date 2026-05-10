#main.py
from textual.app import App, ComposeResult
from textual.screen import ModalScreen
from textual.widgets import Header, Footer, TextArea, Input, Button, Static, ListView, ListItem
from textual.containers import Container, Vertical
from textual.screen import ModalScreen
from .connect import connect_ssh, is_folder

class SSHDialog(ModalScreen):
    CSS = """
    SSHDialog {
        align: center middle;   /* căn giữa màn hình */
    }
    Vertical {
        width: 60%;             /* nhỏ lại, ví dụ 60% chiều ngang */
        max-width: 80;          /* hoặc giới hạn tối đa 80 ký tự */
        border: double white;   /* viền retro */
        background: #0000AA;    /* nền xanh DOS */
        color: #AAAAAA;
        padding: 2;
    }
    Input, Button {
        margin: 1;
    }
    """
    def compose(self) -> ComposeResult:
        yield Vertical(
            Static("Kết nối SSH", classes="title"),
            Input(placeholder="Host", value="m.tail8b0403.ts.net", id="host"),
            Input(placeholder="User", value="vp", id="user"),
            Input(placeholder="Password", password=True, value="0236", id="password"),
            Button("Connect", id="connect"),
            Button("Cancel", id="cancel"),
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "connect":
            host = self.query_one("#host", Input).value
            user = self.query_one("#user", Input).value
            pwd  = self.query_one("#password", Input).value
            self.dismiss({"host": host, "user": user, "pwd": pwd})
        else:
            self.dismiss(None)

class FolderDialog(ModalScreen):
    def __init__(self, folders: list[str]):
        super().__init__()
        self.folders = folders

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static("Chọn folder project", classes="title"),
            ListView(*[ListItem(Static(f)) for f in self.folders], id="folder_list") if self.folders else Static("No project folders found in the current directory."),
            Button("Select Folder", id="select", disabled=not self.folders),
            Button("Cancel", id="cancel"),
        )

    def on_mount(self) -> None:
        if self.folders:
            self.query_one("#folder_list", ListView).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "select" and self.folders:
            selected = self.query_one("#folder_list", ListView).highlighted_child
            if selected:
                folder_name = selected.query_one(Static).renderable
                self.dismiss(folder_name)
        else:
            self.dismiss(None)

class RetroCode(App):
    def on_mount(self) -> None:
        self.run_worker(self._startup)

    async def _startup(self) -> None:
        result = await self.push_screen_wait(SSHDialog())
        if not result:
            return

        creds = result
        self.notify("Connecting to SSH...", title="RetroCode")
        client = connect_ssh(creds["host"], creds["user"], creds["pwd"])
        if not client:
            self.notify("Kết nối SSH thất bại!", title="RetroCode")
            return

        self.notify(f"SSH tới {creds['user']}@{creds['host']} thành công!", title="RetroCode")
        try:
            sftp = client.open_sftp()
            all_items = sftp.listdir(".")
            folders = [f for f in all_items if is_folder(sftp, f)]
            folder = await self.push_screen_wait(FolderDialog(folders))
            if folder:
                self.notify(f"Đã chọn folder: {folder}", title="RetroCode")
            else:
                self.notify("Folder selection canceled.", title="RetroCode")
        except Exception as e:
            self.notify(f"Error accessing SFTP: {e}", title="RetroCode")

    MOUSE_SUPPORT = True
    # 1. Định nghĩa phím tắt (y hệt Turbo C ngày xưa)
    BINDINGS = [
        ("f1", "ask_ai", "Help (AI)"),
        ("f2", "save", "Save"),
        ("f3", "open", "Open"),
        ("f10", "quit", "Quit"),
    ]

    # 2. Giao diện (Màu xanh huyền thoại)
    CSS = """
    Screen {
        background: #0000AA;
    }
    TextArea {
        width: 100%;
        height: 100%;
        background: #0000AA;
        color: #AAAAAA;
        border: double #FFFFFF;
        margin: 1 2;
    }
    Header {
        background: #AAAAAA;
        color: #000000;
    }
    Footer {
        background: #AAAAAA;
        color: #000000;
    }
    """

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        # TextArea là nơi bạn gõ code, hỗ trợ sẵn highlight cho Python
        yield TextArea.code_editor("", language="python", id="editor")
        yield Footer()

    # 3. Xử lý sự kiện khi bấm F1 (Gemini)
    def action_ask_ai(self) -> None:
        # Tạm thời chỉ thông báo, sau này mình sẽ gọi API Gemini ở đây
        self.notify("Đang gọi cụ đồ Gemini hỗ trợ...", title="RetroAI")

# QUAN TRỌNG: Phải có hàm main() này thì pipx mới gọi được
def main():
    app = RetroCode()
    app.run()

if __name__ == "__main__":
    main()