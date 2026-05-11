# src/retrocode/main.py
from os import path
import os
from platform import node
import posixpath
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets.text_area import Selection
from textual.widgets import (
    Header,
    Footer,
    TextArea,
    Input,
    Button,
    Static,
    ListView,
    ListItem,
    Tree,
)
from textual.containers import Container, Vertical, Horizontal
from textual.screen import ModalScreen
from retrocode.connect import connect_ssh, is_folder
from textual.events import MouseEvent, MouseUp
import pyperclip

from src.retrocode.retrotoolbar import RetroToolbar


def clear_editor(app: App) -> None:
    """Xóa nội dung trong Code Editor"""
    try:
        editor = app.query_one("#editor", TextArea)
        editor.load_text("")  # nạp chuỗi rỗng
    except Exception as e:
        app.notify(f"Error clearing editor: {e}", title="RetroCode")


class RetroHeader(Header):
    def format_title(self) -> str:
        return super().format_title()


class SSHDialog(ModalScreen):
    CSS = """
        SSHDialog {
            align: center middle;      /* căn giữa modal theo cả hai chiều */
        }

        Vertical {
            width: 60%;                /* chiều ngang */
            height: auto;              /* tự co theo nội dung */
            max-height: 24;            /* giới hạn chiều cao nếu cần */
            border: double white;
            background: #0000AA;
            color: #AAAAAA;
            padding: 2;
            align: center middle;      /* căn giữa nội dung bên trong */
        }

        Input {
            margin: 1;
            border: tall white;
            background: #0000AA;
            color: #AAAAAA;
        }
        Button {
            background: green;          /* nền xanh lá */
            color: black;               /* chữ đen hoặc trắng tùy bạn */
            border: heavy green;
            text-style: bold;           /* chữ đậm */
            padding: 0 1;               /* khoảng cách trong nút */
            height: 3;                  /* chiều cao cố định */
            align: center middle;       /* căn giữa chữ */
            margin-left: 2;              /* khoảng cách giữa các nút */
        }

        Button:hover {
            background: yellow;           /* hiệu ứng hover sáng hơn */
            color: black;
            border: heavy yellow;
        }

        .row {
            width: 100%;
        }
        .half {
            width: 50%;
            padding-right: 1;
            padding-left: 1;
        }

        """

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static("Kết nối SSH", classes="title"),
            Input(placeholder="Host", value="m.tail8b0403.ts.net", id="host"),
            Input(placeholder="User", value="vp", id="user"),
            Input(placeholder="Password", password=True, value="0236", id="password"),
            Horizontal(
                Button("Connect", id="connect"),
                Button("Disconnect/Open Current Dir", id="disconnect"),
                Button("Cancel", id="cancel"),
            ),
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "connect":
            host = self.query_one("#host", Input).value
            user = self.query_one("#user", Input).value
            pwd = self.query_one("#password", Input).value
            # Trả về action connect
            self.dismiss({"action": "connect", "host": host, "user": user, "pwd": pwd})
        elif event.button.id == "disconnect":
            self.dismiss({"action": "disconnect"})

        else:
            self.dismiss(None)


class FolderDialog(ModalScreen):
    def __init__(self, folders: list[str]):
        super().__init__()
        self.folders = folders

    def compose(self) -> ComposeResult:
        yield Vertical(
            # Phần header/status cố định
            Container(
                Static(
                    f"SSH Status: {'Connected' if getattr(self.app, 'ssh_client', None) else 'Disconnected'}",
                    classes="ssh_status",
                ),
                Static("Chọn folder project", classes="title"),
            ),
            # Phần danh sách folder chiếm phần còn lại
            Container(
                (
                    ListView(
                        *[ListItem(Static(f)) for f in self.folders], id="folder_list"
                    )
                    if self.folders
                    else Static("No project folders found in the current directory.")
                ),
                classes="list_container",
            ),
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
    CSS_PATH = "style.tcss"
    MOUSE_SUPPORT = True

    def __init__(self):
        super().__init__()
        self.ssh_client = None
        self.sftp = None
        self.current_path = None
        self.current_file = None

    def on_ready(self) -> None:
        tree = self.query_one("#explorer", Tree)
        tree.focus()
        self.run_worker(self._startup)

    async def _startup(self) -> None:
        result = await self.push_screen_wait(SSHDialog())
        if not result:

            return

        if result["action"] == "disconnect":
            if self.ssh_client:
                try:
                    self.ssh_client.close()
                    self.ssh_client = None
                    self.sftp = None
                    self.update_ssh_status(False)
                    self.notify("Đã ngắt kết nối SSH.", title="RetroCode")
                except Exception as e:
                    self.notify(f"Lỗi khi ngắt SSH: {e}", title="RetroCode")
            local_path = os.getcwd()
            self.notify(f"Mở thư mục hiện hành: {local_path}", title="RetroCode")
            await self.populate_explorer(local_path)
            self.update_ssh_status(False)
            clear_editor(self)
            self.current_file = None
            return

        if result["action"] == "connect":
            # Ngắt kết nối hiện tại trước khi connect mới
            if self.ssh_client:
                try:
                    self.ssh_client.close()
                    self.ssh_client = None
                    self.sftp = None
                    self.notify("Đã ngắt kết nối SSH cũ.", title="RetroCode")
                except Exception as e:
                    self.notify(f"Lỗi khi ngắt SSH cũ: {e}", title="RetroCode")

            creds = result
            self.notify("Connecting to SSH...", title="RetroCode")
            self.ssh_client = connect_ssh(creds["host"], creds["user"], creds["pwd"])
            if not self.ssh_client:
                self.notify("Kết nối SSH thất bại!", title="RetroCode")
                self.update_ssh_status(False)
                return

            self.notify(
                f"SSH tới {creds['user']}@{creds['host']} thành công!",
                title="RetroCode",
            )
            self.update_ssh_status(True, creds)
            self.ssh_creds = creds
            clear_editor(self)
            self.current_file = None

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
                    with self.sftp.open(path, "r") as file:
                        content = file.read().decode("utf-8")
                else:
                    # Nếu đang duyệt local filesystem
                    with open(path, "r", encoding="utf-8") as file:
                        content = file.read()

                editor = self.query_one("#editor", TextArea)
                editor.load_text(content)

                # 👉 cập nhật file hiện tại cho cả hai nhánh
                self.current_file = path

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
                    file_node.allow_expand = False  # <-- thêm dòng này
        except Exception as e:
            self.notify(f"Error loading subfolders: {e}", title="RetroCode")

    # 1. Định nghĩa phím tắt (y hệt Turbo C ngày xưa)
    BINDINGS = [
        ("ctrl+f1", "ssh", "SSH"),
        ("f1", "ask_ai", "Help(AI)"),
        ("f2", "save", "Save"),
        ("f3", "open", "Open(Show/Hide)"),
        ("f4", "terminal", "Terminal"),
        ("f5", "copy", "Copy"),
        Binding("f7", "retro_paste", "Paste", priority=True, show=True),
        ("f10", "quit", "Quit"),
    ]

    def on_key(self, event) -> None:
        # Giữ nguyên để đánh chặn F7
        if event.key == "f7":
            self.action_retro_paste()
            event.stop()
            event.prevent_default()

    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        # event.control chính là cái TextArea đang gửi thông báo
        event.control.scroll_cursor_visible()

    # Mẹo để Footer luôn hiện phím tắt của App
    def on_mount(self):
        self.query_one("#editor").focus()

    TextArea.BINDINGS.append(
        Binding("f7", "retro_paste", "Paste", priority=True, show=True)
    )

    def action_retro_paste(self) -> None:
        try:
            editor = self.query_one("#editor", TextArea)
            pasted_text = pyperclip.paste()

            if pasted_text:
                # 1. Nếu đang có bôi đen cái gì đó, xóa nó đi trước để tránh loạn vị trí
                if not editor.selection.is_empty:
                    editor.delete(editor.selection.start, editor.selection.end)

                # 2. Lưu vị trí "vàng" - nơi bắt đầu dán
                start_pos = editor.cursor_location

                # 3. Chèn văn bản
                editor.insert(pasted_text)

                # 4. Lấy vị trí kết thúc sau khi chèn
                end_pos = editor.cursor_location

                # 5. Thực hiện bôi đen đoạn vừa dán
                from textual.widgets.text_area import Selection

                editor.selection = Selection(start_pos, end_pos)

                # 6. Ép editor cuộn màn hình đến đoạn vừa dán nếu nó dài
                editor.scroll_cursor_visible()

                # self.notify("Đã Paste & Highlight", title="RetroCode")
            else:
                self.notify("Clipboard trống!", severity="warning")
        except Exception as e:
            self.notify(f"Lỗi: {str(e)}", severity="error")

    # Khi tiêu điểm thay đổi, ép Footer quét lại toàn bộ Bindings
    def on_descendant_focus(self) -> None:
        try:
            self.query_one(Footer).refresh()
        except:
            pass

    def action_copy(self) -> None:
        editor = self.query_one("#editor", TextArea)
        if not editor.selection.is_empty:
            copied_text = editor.selected_text

            # Ghi trực tiếp vào clipboard hệ thống
            pyperclip.copy(copied_text)

            # Vẫn giữ notify để biết là đã chạy
            self.notify(f"Copied: {copied_text[:20]}...", title="RetroCode")
        else:
            self.notify("Hãy bôi đen văn bản trước!", severity="warning")

    def action_ssh(self) -> None:
        """Ctrl+F1 hoặc click nút SSH"""
        # KHÔNG ngắt kết nối ở đây nữa
        # self.notify("Mở SSHDialog...", title="RetroCode")
        self.run_worker(self._startup)

    def action_ask_ai(self) -> None:
        """F1 hoặc click Help(AI)"""
        self.notify("Đang gọi cụ đồ Gemini hỗ trợ...", title="RetroAI")

    def action_save(self) -> None:
        """F2 hoặc click Save"""
        editor = self.query_one("#editor", TextArea)

        # Nếu chưa mở file nào
        if not self.current_file:
            self.notify("Không có file nào đang mở để lưu!", title="RetroCode")
            return

        content = editor.text
        try:
            if self.sftp:
                # Lưu qua SFTP
                with self.sftp.open(self.current_file, "w") as file:
                    file.write(content.encode("utf-8"))
            else:
                # Lưu file local
                with open(self.current_file, "w", encoding="utf-8") as file:
                    file.write(content)

            self.notify(f"Đã lưu {self.current_file}", title="RetroCode")
        except Exception as e:
            self.notify(f"Lỗi khi lưu {self.current_file}: {e}", title="RetroCode")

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
        if self.ssh_client:
            try:
                self.ssh_client.close()
                self.ssh_client = None
                self.sftp = None
                self.notify("Đã ngắt kết nối SSH cũ.", title="RetroCode")
            except Exception as e:
                self.notify(f"Lỗi khi ngắt SSH cũ: {e}", title="RetroCode")
        self.notify("Thoát ứng dụng...", title="RetroCode")
        self.exit()

    def compose(self) -> ComposeResult:
        with Vertical():
            # yield RetroHeader(show_clock=True)
            yield RetroToolbar()

            # Main content
            with Horizontal():
                yield Tree("Project Explorer", id="explorer")
                c_editor = TextArea.code_editor(
                    language="python",
                    theme="css",  # Dùng CSS để tự chỉnh màu nền xanh chữ vàng
                    show_line_numbers=True,  # Có số dòng cho nó chuyên nghiệp
                    tab_behavior="indent",  # Chắc chắn phải thụt lề được
                    placeholder="/* Sẵn sàng lập trình cùng RetroCode... */",
                    id="editor",
                    soft_wrap=True,
                    highlight_cursor_line=True,
                )
                c_editor._bindings.bind("f7", "retro_paste", description="Paste")
                setattr(c_editor, "action_retro_paste", self.action_retro_paste)
                yield c_editor
                # Ép phím F7 vào thẳng bộ nhớ của Editor để Footer nhận diện được
            # yield Footer()

    def update_ssh_status(self, connected: bool, creds=None):
        self.ssh_creds = creds if connected and creds else None
        # ép Header refresh lại
        try:
            header = self.query_one(RetroHeader)
            # ép cập nhật lại title
            header.update(header.format_title())
        except Exception:
            pass

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "explorer_toggle":
            tree = self.query_one("#explorer", Tree)
            tree.display = not tree.display  # toggle show/hide
        elif event.button.id == "ssh":
            self.notify("SSH menu clicked", title="RetroCode")


def main():
    app = RetroCode()
    app.run()


if __name__ == "__main__":
    main()
