#main.py
from os import path
import os
from platform import node
import posixpath
from textual.app import App, ComposeResult
from textual.screen import ModalScreen
from textual.widgets import Header, Footer, TextArea, Input, Button, Static, ListView, ListItem, Tree
from textual.containers import Container, Vertical, Horizontal
from textual.screen import ModalScreen
from retrocode.connect import connect_ssh, is_folder
from textual.events import MouseEvent, MouseUp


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
    Screen {
        background: #0000AA;
    }



    /* Node khi hover */
    Tree > .tree--hover {
        background: #FFFF00 !important;  /* nền vàng */
        color: #000000 !important;       /* chữ đen */
    }

    Tree > .tree--highlight {
        background: #00FF00 !important;  /* nền xanh lá */
        color: #000000 !important;       /* chữ đen */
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
    CSS_PATH = None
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
            # Nếu Cancel → mở folder hiện hành
            local_path = os.getcwd()
            self.notify(f"Mở thư mục hiện hành: {local_path}", title="RetroCode")
            await self.populate_explorer(local_path)
            return

        # Nếu có thông tin → kết nối SSH
        creds = result
        self.notify("Connecting to SSH...", title="RetroCode")
        self.ssh_client = connect_ssh(creds["host"], creds["user"], creds["pwd"])
        if not self.ssh_client:
            self.notify("Kết nối SSH thất bại!", title="RetroCode")
            return

        self.notify(f"SSH tới {creds['user']}@{creds['host']} thành công!", title="RetroCode")
        try:
            self.sftp = self.ssh_client.open_sftp()
            self.current_path = self.sftp.normalize(".")
            await self.populate_explorer(self.current_path)
        except Exception as e:
            self.notify(f"Error accessing SFTP: {e}", title="RetroCode")

    async def populate_explorer(self, path: str) -> None:
        try:
            tree = self.query_one("#explorer", Tree)
            tree.clear()

            # Gán path hiện hành vào root node
            root = tree.root
            root.label = f"{path}"
            root.data = path
            root.allow_expand = True

            # Duyệt nội dung thư mục
            if self.sftp:
                items = self.sftp.listdir(path)
                for item in sorted(items):
                    item_path = posixpath.join(path, item)
                    if is_folder(self.sftp, item_path):
                        sub_node = root.add(item, data=item_path)
                        sub_node.allow_expand = True
                    else:
                        file_node = root.add(item, data=item_path)
                        file_node.allow_expand = False
            else:
                items = os.listdir(path)
                for item in sorted(items):
                    item_path = os.path.join(path, item)
                    if os.path.isdir(item_path):
                        sub_node = root.add(item, data=item_path)
                        sub_node.allow_expand = True
                    else:
                        file_node = root.add(item, data=item_path)
                        file_node.allow_expand = False

            root.expand()
        except Exception as e:
            self.notify(f"Error loading explorer: {e}", title="RetroCode")

    def on_tree_node_selected(self, event: Tree.NodeSelected) -> None:
        node = event.node
        if not node.allow_expand:
            # Nếu là file → mở nội dung
            self._handle_tree_node(node)
        # Nếu là thư mục thì không expand ở đây, để dành cho double‑click trong on_mouse_up


    def on_mouse_up(self, event: MouseUp) -> None:
        # Kiểm tra double‑click
        if getattr(event, "clicks", 1) == 2:
            tree = self.query_one("#explorer", Tree)
            node = tree.cursor_node
            if node and node.allow_expand:
                if node.is_expanded:
                    node.collapse()
                else:
                    node.expand()

    def _handle_tree_node(self, node) -> None:
        if not node.data:
            return

        path = node.data
        try:
            if node.allow_expand:
                if node.is_expanded:
                    node.collapse()
                else:
                    node.expand()
            else:
                # Nếu đang dùng SFTP
                if self.sftp:
                    with self.sftp.open(path, 'r') as file:
                        content = file.read().decode('utf-8')
                else:
                    # Nếu đang duyệt local filesystem
                    with open(path, 'r', encoding='utf-8') as file:
                        content = file.read()

                editor = self.query_one("#editor", TextArea)
                editor.load_text(content)
                self.notify(f"Loaded: {path}", title="RetroCode")
        except Exception as e:
            self.notify(f"Error opening {path}: {e}", title="RetroCode")


    def on_tree_node_expanded(self, event: Tree.NodeExpanded) -> None:
        if event.node.data:
            if self.sftp:
                if is_folder(self.sftp, event.node.data):
                    self.run_worker(self._load_subfolders(event.node))
            else:
                if os.path.isdir(event.node.data):
                    self.run_worker(self._load_local_subfolders(event.node))
                    
    async def _load_local_subfolders(self, node) -> None:
        try:
            if node.children:
                return
            path = node.data
            items = os.listdir(path)

            for item in sorted(items):
                item_path = os.path.join(path, item)
                if os.path.isdir(item_path):
                    sub_node = node.add(item, data=item_path)
                    sub_node.allow_expand = True
                else:
                    file_node = node.add(item, data=item_path)
                    file_node.allow_expand = False
        except Exception as e:
            self.notify(f"Error loading local subfolders: {e}", title="RetroCode")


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
    ENABLE_THEME = False   # tắt palette theme 
    CSS_PATH = None

    # 1. Định nghĩa phím tắt (y hệt Turbo C ngày xưa)
    BINDINGS = [
        ("ctrl+f1", "ssh", "SSH"),
        ("f1", "ask_ai", "Help(AI)"),
        ("f2", "save", "Save"),
        ("f3", "open", "Open(Show/Hide)"),
        ("f4", "terminal", "Terminal"),  # đổi F4 thành Terminal
        ("f10", "quit", "Quit"),
    ]
    
    def action_ssh(self) -> None:
        """Ctrl+F1 hoặc click nút SSH"""
        self.notify("Mở SSHDialog...", title="RetroCode")
        self.run_worker(self._startup)

    def action_ask_ai(self) -> None:
        """F1 hoặc click Help(AI)"""
        self.notify("Đang gọi cụ đồ Gemini hỗ trợ...", title="RetroAI")

    def action_save(self) -> None:
        """F2 hoặc click Save"""
        self.notify("Save chưa implement", title="RetroCode")

    def action_open(self) -> None:
        """F3 hoặc click Explorer"""
        tree = self.query_one("#explorer", Tree)
        tree.display = not tree.display
        # self.notify("Toggled Project Explorer", title="RetroCode")

    def action_terminal(self) -> None:
        """F4 hoặc click Terminal"""
        self.notify("Mở terminal (chưa implement)", title="RetroCode")

    def action_quit(self) -> None:
        """F10 hoặc click Quit"""
        self.notify("Thoát ứng dụng...", title="RetroCode")
        self.exit()



    # 2. Giao diện (Màu xanh huyền thoại)
    CSS = """
    Screen {
        background: #0000AA; /* nền xanh DOS */
    }
    TextArea#editor {
        background: #0000AA !important;
        color: #FFFF00 !important;
    }


    TextArea {
        width: 1fr;
        height: 100%;
        background: #0000AA !important;   /* nền xanh DOS */
        color: #FFFF00 !important;        /* chữ vàng sáng */
        border: double #AAAAAA;
        margin: 1 2 1 0;
    }

    /* Thanh menu trên cùng */
    Header {
        background: #AAAAAA; /* xám nhạt như Turbo C */
        color: #000000 !important;      /* chữ đen */
        
    }

    /* Thanh trạng thái dưới cùng */
    Footer {
        background: #111111;
        color: #000000 !important;      /* chữ đen */
        
    }

    /* Thanh công cụ hoặc sidebar */
    TopMenu {
        height: 3;
        max-height: 3;
        background: #000088;
        color: #FFFFFF;
        border: double #AAAAAA;
        align: center middle;
    }

    TopMenu Button {
        height: 100%;
        margin: 0 1;
        padding: 0 1;
        text-align: center;
        background: #000088;
        border: none;
    }

    TopMenu Button:hover {
        background: #0000AA;
        color: yellow;
    }

    /* Explorer bên trái */
    Tree {
        width: 40;
        height: 100%;
        background: #000088;
        color: #AAAAAA;
        border: double #FFFFFF;
        margin: 1 0 1 1;
    }

    """

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)  
        # Main content
        with Horizontal():
            yield Tree("Project Explorer", id="explorer")
            yield TextArea("", id="editor", language="python")
            #yield TextArea.code_editor("", language="python", id="editor")
        yield Footer()


    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "explorer_toggle":
            tree = self.query_one("#explorer", Tree)
            tree.display = not tree.display   # toggle show/hide
        elif event.button.id == "ssh":
            self.notify("SSH menu clicked", title="RetroCode")
        
    



def main():
    app = RetroCode()
    app.run()

if __name__ == "__main__":
    main()