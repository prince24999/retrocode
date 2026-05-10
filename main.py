#main.py
from os import path
from platform import node
import posixpath
from textual.app import App, ComposeResult
from textual.screen import ModalScreen
from textual.widgets import Header, Footer, TextArea, Input, Button, Static, ListView, ListItem, Tree
from textual.containers import Container, Vertical, Horizontal
from textual.screen import ModalScreen
from retrocode.connect import connect_ssh, is_folder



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
class PathDialog(ModalScreen):
    """Dialog cho user chọn đường dẫn để tìm project folder"""
    CSS = """
    PathDialog {
        align: center middle;
    }
    Vertical {
        width: 60%;
        max-width: 80;
        border: double white;
        background: #0000AA;
        color: #AAAAAA;
        padding: 2;
    }
    Input, Button {
        margin: 1;
    }
    """
    def compose(self) -> ComposeResult:
        yield Vertical(
            Static("Nhập đường dẫn project (~ for home directory)", classes="title"),
            Input(placeholder="Ví dụ: ~ hoặc ~/projects hoặc /var/www", value="~", id="path_input"),
            Button("Browse", id="browse"),
            Button("Cancel", id="cancel"),
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "browse":
            path = self.query_one("#path_input", Input).value
            self.dismiss(path)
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
    ENABLE_NOTIFICATIONS = True
    def __init__(self):
        super().__init__()
        self.ssh_client = None
        self.sftp = None
        self.current_path = None
    def on_mount(self) -> None:
        tree = self.query_one("#explorer", Tree)
        tree.focus()
        self.run_worker(self._startup)

    async def _startup(self) -> None:
        result = await self.push_screen_wait(SSHDialog())
        if not result:
            return

        creds = result
        self.notify("Connecting to SSH...", title="RetroCode")
        self.ssh_client = connect_ssh(creds["host"], creds["user"], creds["pwd"])
        if not self.ssh_client:
            self.notify("Kết nối SSH thất bại!", title="RetroCode")
            return

        self.notify(f"SSH tới {creds['user']}@{creds['host']} thành công!", title="RetroCode")
        try:
            self.sftp = self.ssh_client.open_sftp()
            print(self.sftp.listdir("."))  # Test SFTP connection
            self.current_path = self.sftp.normalize(".")  # Home directory
            await self.populate_explorer(self.current_path)
        except Exception as e:
            self.notify(f"Error accessing SFTP: {e}", title="RetroCode")

    async def populate_explorer(self, path: str) -> None:
        try:
            tree = self.query_one("#explorer", Tree)
            tree.clear()

            root = tree.root
            root.label = "Project Explorer"
            root.data = path      # <-- gán path cho root
            root.allow_expand = True

            # Thêm node home dưới root
            home_node = root.add(f"🏠 {path}", data=path)
            home_node.allow_expand = True
            await self._load_subfolders(home_node)
            home_node.expand()
        except Exception as e:
            self.notify(f"Error loading explorer: {e}", title="RetroCode")


    def on_tree_node_selected(self, event: Tree.NodeSelected) -> None:
        """Handle when a tree node is selected"""
        self._handle_tree_node(event.node)

    def _handle_tree_node(self, node) -> None:
        if not node.data or not self.sftp:
            return

        path = node.data
        try:
            if node.allow_expand:
                if node.is_expanded:
                    node.collapse()
                else:
                    node.expand()
            else:
                with self.sftp.open(path, 'r') as file:
                    content = file.read().decode('utf-8')
                    editor = self.query_one("#editor", TextArea)
                    editor.load_text(content)
                    self.notify(f"Loaded: {path}", title="RetroCode")
        except Exception as e:
            self.notify(f"Error opening {path}: {e}", title="RetroCode")

    def on_tree_node_expanded(self, event: Tree.NodeExpanded) -> None:
        if event.node.data and is_folder(self.sftp, event.node.data):
            self.run_worker(self._load_subfolders(event.node))



    async def _load_subfolders(self, node) -> None:
        try:
            if node.children:
                return
            path = node.data
            items = self.sftp.listdir(path)

            for item in sorted(items):
                item_path = posixpath.join(path, item)
                if is_folder(self.sftp, item_path):
                    sub_node = node.add(f"{item}", data=item_path)
                    sub_node.allow_expand = True
                else:
                    file_node = node.add(f"{item}", data=item_path)
                    file_node.allow_expand = False   # <-- thêm dòng này
        except Exception as e:
            self.notify(f"Error loading subfolders: {e}", title="RetroCode")


    MOUSE_SUPPORT = True
    # 1. Định nghĩa phím tắt (y hệt Turbo C ngày xưa)
    BINDINGS = [
        ("f1", "ask_ai", "Help (AI)"),
        ("f2", "save", "Save"),
        ("f3", "open", "Open"),
        ("f4", "go_home", "Home Dir"),
        ("f5", "go_up", "Parent Dir"),
        ("f6", "refresh", "Refresh"),
        ("f10", "quit", "Quit"),
    ]

    # 2. Giao diện (Màu xanh huyền thoại)
    CSS = """
    Screen {
        background: #0000AA;
    }
    Tree {
        width: 30;
        height: 100%;
        background: #000088;
        color: #AAAAAA;
        border: double #FFFFFF;
        margin: 1 0 1 1;
    }
    TextArea {
        width: 1fr;
        height: 100%;
        background: #0000AA;
        color: #AAAAAA;
        border: double #FFFFFF;
        margin: 1 2 1 0;
    }
    Header {
        background: #AAAAAA;
        color: #000000;
    }
    Footer {
        background: #AAAAAA;
        color: #000000;
    }
    Sidebar {
        width: 3;                
        background: #000088;
        color: #FFFFFF;
        border: double #FFFFFF;
        align: center middle;   
    }

    Sidebar Button {
        width: 100%;
        height: 3;
        margin: 0;
        padding: 0;
        text-align: center;
        background: #000088;
        border: none;
    }
    Sidebar Button:hover {
        background: #0000AA;
        color: yellow;
    }
    Horizontal {
        border-left: solid #FFFFFF;
    }

    """

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal():
            with Vertical(id="sidebar", classes="Sidebar"):
                yield Button("🔌", id="ssh")
                yield Button("📂", id="explorer_toggle")
                yield Button("▶️", id="play")
                yield Button("🔍", id="search")
            yield Tree("Project Explorer", id="explorer")
            yield TextArea.code_editor("", language="python", id="editor")
        yield Footer()


    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "explorer_toggle":
            tree = self.query_one("#explorer", Tree)
            tree.display = not tree.display   # toggle show/hide
        elif event.button.id == "ssh":
            self.notify("SSH menu clicked", title="RetroCode")
        elif event.button.id == "play":
            self.notify("Run/Play clicked", title="RetroCode")
        elif event.button.id == "search":
            self.notify("Search clicked", title="RetroCode")

    def on_mount(self) -> None:
        """Called when the app is mounted"""
        # Focus on the tree explorer
        tree = self.query_one("#explorer", Tree)
        tree.focus()
        # Start SSH connection process
        self.run_worker(self._startup)

    # 3. Xử lý sự kiện khi bấm F1 (Gemini)
    def action_ask_ai(self) -> None:
        # Tạm thời chỉ thông báo, sau này mình sẽ gọi API Gemini ở đây
        self.notify("Đang gọi cụ đồ Gemini hỗ trợ...", title="RetroAI")

    def action_go_home(self) -> None:
        """Go to home directory"""
        if self.sftp:
            self.current_path = self.sftp.normalize(".")
            self.run_worker(self.populate_explorer(self.current_path))

    def action_go_up(self) -> None:
        """Go to parent directory"""
        if self.sftp and self.current_path:
            parent_path = "/".join(self.current_path.split("/")[:-1])
            if parent_path:
                self.current_path = parent_path
                self.run_worker(self.populate_explorer(self.current_path))
            else:
                self.notify("Already at root directory", title="RetroCode")

    def action_refresh(self) -> None:
        """Refresh current directory"""
        if self.sftp and self.current_path:
            self.run_worker(self.populate_explorer(self.current_path))

def main():
    app = RetroCode()
    app.run()

if __name__ == "__main__":
    main()