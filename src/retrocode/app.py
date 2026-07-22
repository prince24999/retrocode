# src/retrocode/app.py
"""Main RetroCode application class."""
import asyncio
import sys
import os
import posixpath
from pathlib import Path
from typing import Optional
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.events import MouseUp
from textual.widgets import (
    DirectoryTree
)
from textual.widgets.tree import TreeNode
from textual.widgets.directory_tree import DirEntry # Thêm import này

from textual.containers import Horizontal, Vertical
from textual.widgets.text_area import Selection
from retrocode.command_factory import CommandFactory
from retrocode.small_button import SmallButton
from retrocode.connect import (
    connect_ssh,
    remote_pwd,
    remote_listdir,
    remote_read_file,
    remote_write_file,
    check_is_sudoer,
)
from retrocode.ssh_dialogs import SSHDialog
from retrocode.regextextarea import RegexTextArea, make_regex_theme
from retrocode.retrotoolbar import RetroToolbar
from retrocode.components import RetroHeader
from retrocode.utils import clear_editor, safe_copy, safe_paste
from retrocode.menu import HamburgerMenu, InputDialog
from retrocode import config
from retrocode.utils import log_to_file
import pathlib
from textual import work

class RemotePath(pathlib.PurePosixPath):
    def __new__(cls, *args, **kwargs):
        is_dir = kwargs.pop("is_dir", None)
        # Call super().__new__ to let pathlib do its job
        self = super().__new__(cls, *args)
        
        # Python 3.12 safety: ensure _raw_paths is always present
        if not hasattr(self, '_raw_paths'):
            # This is a fallback to prevent AttributeError in Python 3.12
            # We try to use args as the raw paths
            try:
                object.__setattr__(self, '_raw_paths', args)
            except AttributeError:
                # If it's a slotted class and we can't set it, we're in trouble,
                # but pathlib.PurePath should have it in slots.
                pass

        if is_dir is not None:
            self._is_dir = is_dir
        elif args and isinstance(args[0], RemotePath):
            self._is_dir = getattr(args[0], '_is_dir', False)
        elif not hasattr(self, '_is_dir'):
            self._is_dir = False
            
        return self

    def __init__(self, *args, **kwargs):
        pass

    @classmethod
    def _from_parts(cls, args):
        obj = super()._from_parts(args)
        # Ensure _raw_paths is set on the new object
        if not hasattr(obj, '_raw_paths'):
            try:
                object.__setattr__(obj, '_raw_paths', args)
            except AttributeError:
                pass
        
        # Handle _is_dir
        if args and isinstance(args[0], RemotePath):
            obj._is_dir = getattr(args[0], '_is_dir', False)
        else:
            obj._is_dir = False
        return obj

    def is_dir(self) -> bool:
        return getattr(self, '_is_dir', False)

    def is_file(self) -> bool:
        return not self.is_dir()

    def resolve(self, strict=False):
        return self

    def expanduser(self):
        return self

    def __repr__(self) -> str:
        return f"RemotePath('{self}')"

class RetroDirectoryTree(DirectoryTree):
    """DirectoryTree tùy biến hỗ trợ cả Local và kết nối SSH từ xa."""

    def __init__(self, path: str | Path, *args, **kwargs) -> None:
        self._initial_raw_path = str(path)
        super().__init__(Path(path) if not config.REMOTE_CONNECTED else path, *args, **kwargs)

    @work
    async def _load_directory(self, node):
        """Ghi đè hàm lấy dữ liệu để Textual tự bọc Worker và tự vẽ giao diện."""
        if config.REMOTE_CONNECTED:
            # Lấy đường dẫn hiện tại của node
            if node.data and hasattr(node.data, "path"):
                remote_path = str(node.data.path)
            else:
                remote_path = str(node.data) if node.data else "/"

            print(f"[DEBUG RetroDirectoryTree] Loading directory for remote_path: {remote_path}", file=sys.stderr)

            try:
                # Chạy remote_listdir trong một thread worker riêng để không block UI chính
                items = await self.run_worker(
                    lambda: remote_listdir(
                        self.app.remote_host,
                        self.app.remote_user,
                        self.app.remote_pwd,
                        remote_path
                    ),
                    thread=True
                ).wait()

                print(f"[DEBUG RetroDirectoryTree] remote_listdir returned {len(items)} items: {items}", file=sys.stderr)

                content = []
                for item, is_dir in items:
                    item_path_str = posixpath.join(remote_path, item)
                    remote_obj = RemotePath(item_path_str, is_dir=is_dir)
                    content.append(remote_obj) # Trả về RemotePath trực tiếp, Textual sẽ tự bọc DirEntry
                
                print(f"[DEBUG RetroDirectoryTree] Prepared {len(content)} RemotePath objects", file=sys.stderr)

                # Trả về một list đúng chuẩn iterable để Textual tự lặp và render
                return content

            except Exception as e:
                print(f"[DEBUG RetroDirectoryTree] Error in _load_directory: {e}", file=sys.stderr)
                self.app.notify(f"Lỗi đồng bộ SSH Directory: {e}", severity="error", title="RetroCode",timeout=30)
                return []
        else:
            # Nếu là Local, trả quyền cho logic gốc và đợi kết quả từ worker của nó
            return await super()._load_directory(node).wait()

    def switch_to_remote(self, target_path: str) -> None:
        """Hàm ép cây chuyển sang môi trường SSH an toàn."""
        self.PATH = RemotePath
        remote_path_obj = RemotePath(target_path, is_dir=True)

        # Cập nhật thuộc tính path của widget
        self.path = remote_path_obj

        # Thiết lập data tối thiểu cho root node để Textual không bị bỡ ngỡ
        self.root.label = posixpath.basename(target_path) or target_path
        # Sử dụng DirEntry chuẩn của Textual để đảm bảo tính tương thích (bao gồm thuộc tính loaded)
        self.root.data = DirEntry(remote_path_obj)

        # Gọi hàm reload chính thống của Textual để nó tự kích hoạt Worker quét thư mục
        self.reload()
class RetroCode(App):
    """Main RetroCode application."""
    async def show_input_dialog(self, option: str):
        """Mở InputDialog bằng push_screen_wait trên main loop."""
        base_path = config.CURRENT_DIR
        self.notify(f"Đang tạo {option} tại {base_path}", title="RetroCode", timeout=30)

        try:
            result = await self.push_screen_wait(InputDialog(f"{option} Name"))
            if not result:
                return

            path_mod = posixpath if getattr(
                self, "remote_connected", False) else os.path
            target_path = path_mod.join(base_path, result)

            action = "mkdir" if option == "New Folder" else "touch"
            status = CommandFactory.run_action(action, target_path, self)

            if status == 0:
                self.notify(f"Đã tạo tại {base_path}", timeout=30)
                await self.refresh_and_restore_explorer(target_path)
            else:
                error_msg = f"Lỗi tạo {option}! Mã lỗi: {status} tại {target_path}"
                self.notify(error_msg, severity="error", timeout=30)
                log_to_file(error_msg)
        except Exception as e:
            error_msg = f"Lỗi hệ thống khi tạo {option}: {str(e)}"
            self.notify(error_msg, severity="error", timeout=30)
            log_to_file(error_msg)
            pass

    def action_toggle_menu(self) -> None:
        """Mở menu (Đã sửa lại thành đồng bộ để không bị mất menu)."""
        async def run_menu():
            # Chờ menu đóng và lấy kết quả trả về
            selected_option = await self.push_screen_wait(HamburgerMenu())

            if not selected_option:
                return

            if selected_option in ["New Folder", "New File"]:
                await self.show_input_dialog(selected_option)
            elif selected_option == "Switch Local/SSH":
                self.notify("Đang chuyển đổi...", title="RetroCode")
                await self.handle_ssh_connection()

        # Đẩy luồng async vào worker của Textual
        self.run_worker(run_menu())

    def compose(self) -> ComposeResult:
        """Compose the application layout."""
        with Vertical():
            yield RetroHeader(show_clock=True)
            yield RetroToolbar()
            with Horizontal():
                with Vertical(id="explorer_panel"):
                    dtree = RetroDirectoryTree(config.BASE_DIR, id="directory_tree")
                    dtree.styles.height = "1fr"
                    yield dtree

                c_editor = RegexTextArea.code_editor(
                    language="python",
                    # theme="monokai",
                    show_line_numbers=False,
                    tab_behavior="indent",
                    # placeholder="/* RetroCode... */",
                    id="editor",
                    soft_wrap=True,
                    highlight_cursor_line=True,
                )
                regex_theme = make_regex_theme()
                c_editor.register_theme(regex_theme)
                c_editor.theme = regex_theme.name
                c_editor._bindings.bind(
                    "f7", "retro_paste", description="Paste")
                setattr(c_editor, "action_retro_paste",
                        self.action_retro_paste)
                yield c_editor

    ENABLE_NOTIFICATIONS = True
    CSS_PATH = "style.tcss"
    MOUSE_SUPPORT = True

    def __init__(self):
        """Initialize the application."""
        super().__init__()
        self.remote_connected = False
        self.remote_host = None
        self.remote_user = None
        self.remote_pwd = None
        self.ssh_creds = None
        self.current_file = None
        self.is_sudoer = False

    def on_ready(self) -> None:
        """Handle ready event."""

        dtree = self.query_one("#directory_tree", DirectoryTree)
        dtree.focus()
        self.run_worker(self._startup)

    async def _startup(self) -> None:
        """Chỉ chạy một lần duy nhất khi ứng dụng startup."""
        dtree = self.query_one("#directory_tree", DirectoryTree)
        try:
            dtree.focus()
        except Exception:
            pass

        # Chỉ nạp đường dẫn ở đây một lần duy nhất lúc mở app
        await dtree.watch_path()

        # Gọi hàm xử lý SSH Dialog độc lập
        #await self.handle_ssh_connection()

    async def handle_ssh_connection(self) -> None:
        """Hàm chuyên trách xử lý đóng/mở/ngắt kết nối SSH và chuyển đổi môi trường hiển thị Tree."""
        result = await self.push_screen_wait(SSHDialog())
        if not result:
            return

        dtree = self.query_one("#directory_tree", RetroDirectoryTree)

        # HÀNH ĐỘNG: NGẮT KẾT NỐI (DISCONNECT) -> QUAY VỀ LOCAL
        if result["action"] == "disconnect":
            if self.remote_connected:
                self.remote_connected = False
                self.remote_host = None
                self.remote_user = None
                self.remote_pwd = None
                self.ssh_creds = None
                self.is_sudoer = False
                self.update_ssh_status(False)
                self.notify("Disconnected from SSH.", title="RetroCode")

            # Cập nhật trạng thái config tập trung về LOCAL
            config.REMOTE_CONNECTED = False
            config.CURRENT_DIR = config.BASE_DIR

            self.notify(f"Opening local directory: {config.BASE_DIR}", title="RetroCode")

            clear_editor(self)
            self.current_file = None

            # Tự động trỏ cây thư mục về lại Local ban đầu và reload
            dtree.PATH = pathlib.Path
            dtree.path = config.BASE_DIR
            return

        # HÀNH ĐỘNG: KẾT NỐI (CONNECT) -> SANG SSH REMOTE
        if result["action"] == "connect":
            if self.remote_connected:
                self.remote_connected = False
                self.remote_host = None
                self.remote_user = None
                self.remote_pwd = None
                self.ssh_creds = None
                self.is_sudoer = False
                self.notify("Disconnected from the previous SSH session.", title="RetroCode")

            creds = result
            self.notify("Connecting to SSH...", title="RetroCode")
            connected = connect_ssh(creds["host"], creds["user"], creds["pwd"])
            if not connected:
                self.notify(
                    "SSH failed! Please install sshpass if using password authentication.",
                    title="RetroCode",
                )
                self.update_ssh_status(False)
                return

            self.remote_connected = True
            self.remote_host = creds["host"]
            self.remote_user = creds["user"]
            self.remote_pwd = creds["pwd"]
            self.ssh_creds = creds

            # Kiểm tra quyền Sudoer để quyết định thư mục Root
            self.is_sudoer = check_is_sudoer(
                self.remote_host, self.remote_user, self.remote_pwd)

            # Xác định thư mục mục tiêu dựa theo yêu cầu của bạn:
            # - Có sudo: load root '/'
            # - Không phải sudo: load home '~' qua hàm remote_pwd có sẵn của connect.py
            if self.is_sudoer:
                self.notify(f"SSH successful! User {creds['user']} has SUDO privileges 🔥", title="RetroCode")
                target_path = "/"
            else:
                self.notify(f"SSH successful! User {creds['user']} is a regular user 🔒", title="RetroCode")
                target_path = remote_pwd(self.remote_host, self.remote_user, self.remote_pwd)

            # Bật trạng thái config tập trung sang REMOTE
            config.REMOTE_CONNECTED = True
            config.CURRENT_DIR = target_path

            clear_editor(self)
            self.current_file = None

            # Cực kỳ quan trọng: Gán đường dẫn mới, RetroDirectoryTree sẽ tự nhận biết config.REMOTE_CONNECTED để quét qua SSH
            # Gọi hàm an toàn đã né được bẫy watch_path của Textual
            try:
                dtree.switch_to_remote(target_path)
            except Exception as e:
                self.notify(f"Error accessing remote shell: {e}", title="RetroCode",timeout=30)

    def on_directory_tree_file_selected(self, event: DirectoryTree.FileSelected) -> None:
        file_path = str(event.path) # Đảm bảo đường dẫn là chuỗi string
        self.current_file = file_path

        # Lấy thư mục chứa file để cập nhật config
        if config.REMOTE_CONNECTED:
            dir_path = posixpath.dirname(file_path)
        else:
            dir_path = str(Path(file_path).parent)

        config.CURRENT_DIR = dir_path
        #self.notify(f"Directory: {config.CURRENT_DIR}", title="RetroCode")

        try:
            # Đọc nội dung file dựa trên môi trường hiện tại
            if config.REMOTE_CONNECTED:
                content = remote_read_file(
                    self.remote_host,
                    self.remote_user,
                    self.remote_pwd,
                    file_path,
                )
            else:
                with open(file_path, "r", encoding="utf-8") as file:
                    content = file.read()

            editor = self.query_one("#editor", RegexTextArea)
            editor.load_text(content)
        except Exception as e:
            error_msg = f"Không thể đọc file {file_path}: {str(e)}"
            self.notify(error_msg, severity="error", timeout=30)
            log_to_file(error_msg)

    def on_directory_tree_directory_selected(self, event: DirectoryTree.DirectorySelected) -> None:
        config.CURRENT_DIR = event.path
        #self.notify(f"Directory: {config.CURRENT_DIR}", title="RetroCode")

    def find_node_by_path(self, dtree: DirectoryTree, path: Path) -> Optional[TreeNode]:
        """Duyệt cây để tìm node có node.data.path == path."""
        to_check = [dtree.root]
        while to_check:
            node = to_check.pop()
            if node.data and getattr(node.data, "path", None) == path:
                return node
            # mở rộng danh sách kiểm tra bằng children
            to_check.extend(node.children)
        return None

    async def refresh_and_restore_explorer(self, target_path: str | None = None):
        """Phương án 1: Khóa luồng xử lý, đợi Worker của Textual chạy xong hoàn toàn."""
        dtree = self.query_one("#directory_tree", DirectoryTree)
        parent_path = dtree.PATH(config.CURRENT_DIR)

        node = self.find_node_by_path(dtree, parent_path)
        if node is None:
            await dtree.reload_node(dtree.root)
            return

        # reload_node thực chất trả về một đối tượng Worker chạy ngầm
        worker = dtree.reload_node(node)

        # KHÓA TẠI ĐÂY: Ép hàm này dừng lại, đợi luồng phụ của Textual nạp đĩa xong 100%
        await worker.wait()

        # Khi worker đã kết thúc, an tâm thao tác UI
        node.expand()
        dtree.select_node(node)
        dtree.focus()

    BINDINGS = [
        ("ctrl+f11", "ssh", "SSH"),
        ("f1", "ask_ai", "Help(AI)"),
        ("f2", "save", "Save"),
        ("f3", "open_explorer", "Open(Show/Hide)"),
        ("f4", "terminal", "Terminal"),
        ("f5", "copy", "Copy"),
        # Binding("f7", "retro_paste", "Paste", priority=True, show=True),
        ("f7", "retro_paste", "Paste"),
        ("f12", "toggle_menu", "Menu"),
        ("f10", "quit", "Quit"),
    ]

    def on_key(self, event) -> None:
        """Handle key events."""
        if event.key == "f7":
            self.action_retro_paste()
            event.stop()
            event.prevent_default()

    def on_text_area_changed(self, event: RegexTextArea.Changed) -> None:
        """Handle text area changes."""
        event.control.scroll_cursor_visible()

    def on_mount(self):
        """Handle mount event."""
        self.query_one("#editor").focus()

    # RegexTextArea.BINDINGS.append(
    #     Binding("f7", "retro_paste", "Paste", priority=True, show=True)
    # )

    def action_retro_paste(self) -> None:
        """Paste text from clipboard into editor."""
        try:
            editor = self.query_one("#editor", RegexTextArea)
            pasted_text = safe_paste()

            if pasted_text:
                if not editor.selection.is_empty:
                    editor.delete(editor.selection.start, editor.selection.end)

                start_pos = editor.cursor_location
                editor.insert(pasted_text)
                end_pos = editor.cursor_location

                editor.selection = Selection(start_pos, end_pos)
                editor.scroll_cursor_visible()

                self.notify("Pasted & Highlight", title="RetroCode")
            else:
                self.notify(
                    "Không thể Paste! Bộ nhớ rỗng hoặc môi trường SSH thiếu X11/xauth.",
                    severity="warning",
                    title="RetroCode"
                )
        except Exception as e:
            self.notify(f"Error: {str(e)}", severity="error",timeout=30)

    def action_copy(self) -> None:
        """Copy selected text from editor to clipboard."""
        editor = self.query_one("#editor", RegexTextArea)
        if not editor.selection.is_empty:
            copied_text = editor.selected_text

            success = safe_copy(copied_text)

            if success:
                self.notify(
                    f"Copied: {copied_text[:20]}...", title="RetroCode")
            else:
                self.notify(
                    "Không thể Copy! Vui lòng kiểm tra cấu hình xauth/X11 Forwarding.",
                    severity="error",
                    title="RetroCode"
                )
        else:
            self.notify("Select text first!", severity="warning")

    def action_ssh(self) -> None:
        """Bấm Ctrl+F11 sẽ gọi thẳng vào hàm xử lý Dialog, không đụng tới dtree.watch_path() nữa."""
        self.run_worker(self.handle_ssh_connection)

    def action_ask_ai(self) -> None:
        """Call AI assistance (not implemented)."""
        self.notify("Calling Gemini...", title="RetroAI")

    def action_save(self) -> None:
        """Save current file."""
        editor = self.query_one("#editor", RegexTextArea)

        if not self.current_file:
            self.notify("No file open to save!", title="RetroCode")
            return

        content = editor.text
        try:
            if self.remote_connected:
                remote_write_file(
                    self.remote_host,
                    self.remote_user,
                    self.remote_pwd,
                    self.current_file,
                    content,
                )
            else:
                with open(self.current_file, "w", encoding="utf-8") as file:
                    file.write(content)

            self.notify(f"Saved {self.current_file}", title="RetroCode")
        except Exception as e:
            error_msg = f"Error saving {self.current_file}: {e}"
            self.notify(error_msg, title="RetroCode", severity="error", timeout=30)
            log_to_file(error_msg)

    def action_open_explorer(self) -> None:
        """Toggle explorer panel visibility."""
        panel = self.query_one("#explorer_panel")
        editor = self.query_one("#editor")

        if panel.display:
            panel.display = False
            editor.styles.width = "100%"
            editor.styles.margin_left = 0
            editor.focus()
        else:
            panel.display = True
            editor.styles.width = "70%"
            editor.styles.margin_left = None

            # QUAN TRỌNG: Tìm đúng widget DirectoryTree nằm BÊN TRONG panel để focus
            try:
                dtree = self.query_one("#directory_tree")
                dtree.focus()
            except Exception:
                panel.focus()  # Fallback nếu không tìm thấy dtree

    def action_terminal(self) -> None:
        """Open terminal (not implemented)."""
        self.notify("Opening terminal (not implemented)", title="RetroCode")

    def action_quit(self) -> None:
        """Quit application."""
        if self.remote_connected:
            self.remote_connected = False
            self.remote_host = None
            self.remote_user = None
            self.remote_pwd = None
            self.ssh_creds = None
            self.notify("Disconnected from old SSH connection.",
                        title="RetroCode")
        self.notify("Exiting application...", title="RetroCode")
        self.exit()

    def update_ssh_status(self, connected: bool, creds=None):
        """Update SSH connection status."""
        self.ssh_creds = creds if connected and creds else None
        try:
            pass
            # header = self.query_one(RetroHeader)
            # header.update(header.format_title())
        except Exception:
            pass

    def on_small_button_pressed(self, event: SmallButton.Pressed) -> None:
        """Handle button press events."""
        if event.button.id == "explorer_toggle":

            dtree = self.query_one("#directory_tree", DirectoryTree)
            dtree.display = not dtree.display
        elif event.button.id == "ssh":
            self.notify("SSH menu clicked", title="RetroCode")