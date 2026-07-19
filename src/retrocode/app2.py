# src/retrocode/app2.py
"""Main RetroCode application class."""
import asyncio
import os
import posixpath

from rich import tree
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.events import MouseUp
from textual.widgets import (
    DirectoryTree,
    Footer,
    Tree
)

from textual.containers import Horizontal, Vertical
from textual.widgets.text_area import Selection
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
from retrocode.menu import HamburgerMenu
from retrocode import config


class RetroCode(App):
    """Main RetroCode application."""

    def action_toggle_menu(self) -> None:
        self.push_screen(HamburgerMenu())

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
        self.current_path = None
        self.current_file = None
        self.is_sudoer = False
        self.current_view_path = None

    def on_ready(self) -> None:
        """Handle ready event."""

        dtree = self.query_one("#directory_tree", DirectoryTree)
        dtree.focus()
        self.run_worker(self._startup)

    async def _startup(self) -> None:
        """Handle application startup."""
        result = await self.push_screen_wait(SSHDialog())
        if not result:
            return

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

            default_path = config.BASE_DIR
            self.notify(
                f"Opening local directory: {default_path}", title="RetroCode")
            self._initialize_explorer_root(default_path)
            self.current_path = default_path
            self.current_view_path = default_path
            await self.populate_explorer(default_path)

            clear_editor(self)
            self.current_file = None
            return

        if result["action"] == "connect":
            if self.remote_connected:
                self.remote_connected = False
                self.remote_host = None
                self.remote_user = None
                self.remote_pwd = None
                self.ssh_creds = None
                self.is_sudoer = False
                self.notify(
                    "Disconnected from the previous SSH session.", title="RetroCode")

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

            self.is_sudoer = check_is_sudoer(
                self.remote_host, self.remote_user, self.remote_pwd)

            if self.is_sudoer:
                self.notify(
                    f"SSH successful! User {creds['user']} has SUDO privileges 🔥", title="RetroCode")
            else:
                self.notify(
                    f"SSH successful! User {creds['user']} is a regular user 🔒", title="RetroCode")

            self.update_ssh_status(True, creds)
            clear_editor(self)
            self.current_file = None

            try:
                # Try to access remote root directory first
                try:
                    self.current_path = config.BASE_DIR
                    remote_listdir(self.remote_host, self.remote_user,
                                   self.remote_pwd, self.current_path)
                except Exception:
                    # Fallback to user's home directory
                    self.current_path = remote_pwd(
                        self.remote_host, self.remote_user, self.remote_pwd)

                self._initialize_explorer_root(self.current_path)
                self.current_view_path = self.current_path
                await self.populate_explorer(self.current_path)
            except Exception as e:
                self.notify(
                    f"Error accessing remote shell: {e}", title="RetroCode")

    def _initialize_explorer_root(self, path: str | None = None) -> str:
        """Initialize the explorer root from the highest available directory."""
        if path:
            candidate = os.path.abspath(path)
        else:
            # Nếu muốn luôn lấy root "/" thì:
            candidate = config.BASE_DIR
            # Nếu muốn luôn lấy thư mục home của user thì:
            # candidate = os.path.expanduser("~")

        config.CURRENT_DIR = candidate
        return config.CURRENT_DIR

    def _get_explorer_root_path(self) -> str:
        """Return the fixed root path for the explorer from config.CURRENT_DIR."""
        return self._initialize_explorer_root()

    async def populate_explorer(self, path: str) -> None:
        """Populate the file explorer while keeping the original root node intact."""

        try:
            root_path = self._get_explorer_root_path()
            listing_path = path or root_path

            dtree = self.query_one("#directory_tree", DirectoryTree)
            dtree.clear()

            root = dtree.root
            root.label = str(root_path)
            root.data = root_path
            root.allow_expand = True

            self.current_path = listing_path
            self.current_view_path = listing_path

            if self.remote_connected:
                items = remote_listdir(
                    self.remote_host,
                    self.remote_user,
                    self.remote_pwd,
                    listing_path,
                )
                for item, is_dir in sorted(items, key=lambda x: x[0])[:300]:
                    item = item.replace("\0", "").strip()
                    if not item:
                        continue
                    item_path = posixpath.join(listing_path, item)
                    if is_dir:
                        sub_node = root.add(item, data=item_path)
                        sub_node.allow_expand = True
                    else:
                        file_node = root.add(item, data=item_path)
                        file_node.allow_expand = False
            else:
                items = os.listdir(listing_path)
                for item in sorted(items):
                    item_path = os.path.join(listing_path, item)
                    if os.path.isdir(item_path):
                        sub_node = root.add(item, data=item_path)
                        sub_node.allow_expand = True
                    else:
                        file_node = root.add(item, data=item_path)
                        file_node.allow_expand = False

            root.expand()
        except Exception as e:
            self.notify(f"Error loading explorer: {e}", title="RetroCode")

    async def refresh_explorer(self, path: str | None = None) -> None:
        """Refresh the explorer contents without changing the root path."""
        target_path = self._get_explorer_root_path()
        if target_path:
            await self.populate_explorer(target_path)

    async def refresh_and_restore_explorer(self) -> None:
        """Refresh explorer while preserving expanded and selected nodes."""
        dtree = self.query_one("#directory_tree", DirectoryTree)
        dtree.unselect()
        # Lưu trạng thái expand và node được chọn
        expanded_nodes = []

        def collect_expanded(node):
            if node.is_expanded and node.data:
                expanded_nodes.append(node.data)
            for child in node.children:
                collect_expanded(child)
        collect_expanded(tree.root)

        selected_data = tree.cursor_node.data if tree.cursor_node else None

        # Luôn giữ root là "/"
        root_path = config.BASE_DIR
        await self.populate_explorer(root_path)

        # Khôi phục expand
        def restore_expanded(node):
            if node.data in expanded_nodes:
                node.expand()
            for child in node.children:
                restore_expanded(child)
        restore_expanded(tree.root)

        # Khôi phục node được chọn sau khi Tree render xong
        if selected_data:
            def find_node_by_data(node, data):
                if node.data == data:
                    return node
                for child in node.children:
                    found = find_node_by_data(child, data)
                    if found:
                        return found
                return None

            new_node = find_node_by_data(tree.root, selected_data)
            if new_node:
                # Đợi Tree render xong rồi mới chọn node
                self.call_later(
                    lambda: tree.move_cursor_to_line(new_node.line))
                self.call_later(lambda: tree.action_select_cursor())
                self.call_later(lambda: tree.select_node(new_node))
                self.call_later(lambda: tree.scroll_to_node(new_node))
                self.call_later(lambda: tree.focus())

    def on_tree_node_selected(self, event) -> None:
        """Handle tree node selection without changing the explorer root."""

        node = event.node
        if node.data:
            self.current_path = node.data
            self.current_view_path = node.data
            config.CURRENT_DIR = self.current_view_path

            if not node.allow_expand:
                path_mod = posixpath if self.remote_connected else os.path
                self.current_path = path_mod.dirname(node.data)
                self.current_view_path = self.current_path
                config.CURRENT_DIR = self.current_path

            self.notify(f"{config.CURRENT_DIR}",
                        title="Selected on Click", timeout=5)

    def on_mouse_up(self, event: MouseUp) -> None:
        """Handle mouse up event."""

        if getattr(event, "clicks", 1) == 2:
            dtree = self.query_one("#directory_tree", DirectoryTree)
            node = dtree.cursor_node
            if node and node.allow_expand:
                if node.is_expanded:
                    node.collapse()
                else:
                    node.expand()

    def _handle_tree_node(self, node) -> None:
        """Handle tree node click."""
        if not node.data:
            return

        path = node.data
        try:
            if not node.allow_expand:
                if self.remote_connected:
                    content = remote_read_file(
                        self.remote_host,
                        self.remote_user,
                        self.remote_pwd,
                        path,
                    )
                else:
                    with open(path, "r", encoding="utf-8") as file:
                        content = file.read()

                editor = self.query_one("#editor", RegexTextArea)
                editor.load_text(content)
                self.current_file = path

        except Exception as e:
            self.notify(f"Error opening {path}: {e}", title="RetroCode")

    def on_tree_node_expanded(self, event) -> None:
        """Handle tree node expansion."""
        # if event.node.data:
        #     if self.remote_connected:
        #         self.run_worker(self._load_remote_subfolders(event.node))
        #     else:
        #         if os.path.isdir(event.node.data):
        #             self.run_worker(self._load_local_subfolders(event.node))
        pass

    async def _load_local_subfolders(self, node) -> None:
        """Load local subfolders asynchronously."""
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
            self.notify(
                f"Error loading local subfolders: {e}", title="RetroCode")

    async def _load_remote_subfolders(self, node) -> None:
        """Load remote subfolders asynchronously."""
        try:
            if node.children:
                return
            path = node.data

            items = remote_listdir(
                self.remote_host,
                self.remote_user,
                self.remote_pwd,
                path,
            )
            for item, is_dir in sorted(items, key=lambda x: x[0])[:500]:
                item = item.replace("\0", "").strip()
                if not item:
                    continue
                item_path = posixpath.join(path, item)
                if is_dir:
                    sub_node = node.add(item, data=item_path)
                    sub_node.allow_expand = True
                else:
                    file_node = node.add(item, data=item_path)
                    file_node.allow_expand = False
        except Exception as e:
            self.notify(
                f"Error loading remote subfolders: {e}", title="RetroCode")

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

    RegexTextArea.BINDINGS.append(
        Binding("f7", "retro_paste", "Paste", priority=True, show=True)
    )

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
            self.notify(f"Error: {str(e)}", severity="error")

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

    def on_descendant_focus(self) -> None:
        """Handle descendant focus event."""
        try:
            self.query_one(Footer).refresh()
        except:
            pass

    def action_ssh(self) -> None:
        """Show SSH connection dialog."""
        self.run_worker(self._startup)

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
            self.notify(
                f"Error saving {self.current_file}: {e}", title="RetroCode")

    def action_open(self) -> None:
        """Toggle explorer panel visibility."""
        panel = self.query_one("#explorer_panel")
        editor = self.query_one("#editor")

        if panel.display:
            panel.display = False
            editor.styles.width = "100%"
            editor.styles.margin_left = 0
        else:
            panel.display = True
            editor.styles.width = "70%"
            editor.styles.margin_left = None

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

    def compose(self) -> ComposeResult:
        """Compose the application layout."""
        with Vertical():
            yield RetroHeader(show_clock=True)
            yield RetroToolbar()
            with Horizontal():
                with Vertical(id="explorer_panel"):

                    # tree = Tree("Project Explorer", id="explorer")
                    # tree.styles.height = "1fr"
                    # yield tree
                    dtree = DirectoryTree(
                        config.CURRENT_DIR, id="directory_tree")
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

    def update_ssh_status(self, connected: bool, creds=None):
        """Update SSH connection status."""
        self.ssh_creds = creds if connected and creds else None
        try:
            header = self.query_one(RetroHeader)
            header.update(header.format_title())
        except Exception:
            pass

    def on_small_button_pressed(self, event: SmallButton.Pressed) -> None:
        """Handle button press events."""
        if event.button.id == "explorer_toggle":

            dtree = self.query_one("#directory_tree", DirectoryTree)
            dtree.display = not dtree.display
        elif event.button.id == "ssh":
            self.notify("SSH menu clicked", title="RetroCode")
        elif event.button.id == "upfolder":
            if self.current_path and self.current_path != "/":
                if self.remote_connected:
                    import posixpath as path_mod
                else:
                    import os.path as path_mod

                parent_path = path_mod.dirname(self.current_path)
                if not parent_path or parent_path == "":
                    parent_path = "/"

                self.run_worker(self.populate_explorer(parent_path))
                self.current_path = parent_path
