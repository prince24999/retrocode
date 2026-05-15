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
from retrocode.connect import (
    connect_ssh,
    remote_pwd,
    remote_listdir,
    remote_read_file,
    remote_write_file,
)
from textual.events import MouseEvent, MouseUp
import pyperclip

from pygments.styles import get_style_by_name
from pygments.token import Token
from rich.style import Style
from textual._text_area_theme import TextAreaTheme

from src.retrocode.retrotoolbar import RetroToolbar


def clear_editor(app: App) -> None:
    """Xóa nội dung trong Code Editor"""
    try:
        editor = app.query_one("#editor", TextArea)
        editor.load_text("")  # nạp chuỗi rỗng
    except Exception as e:
        app.notify(f"Error clearing editor: {e}", title="RetroCode")


def create_pygments_text_area_theme(
    style_name: str = "monokai", theme_name: str = "pygments_monokai"
) -> TextAreaTheme:
    pyg_style = get_style_by_name(style_name)

    def style_for_token(token) -> Style | None:
        token_style = pyg_style.style_for_token(token)
        if not token_style:
            return None
        return Style(
            color=f"#{token_style['color']}" if token_style.get("color") else None,
            bgcolor=(
                f"#{token_style['bgcolor']}" if token_style.get("bgcolor") else None
            ),
            bold=token_style.get("bold"),
            italic=token_style.get("italic"),
            underline=token_style.get("underline"),
            strike=token_style.get("strike"),
        )

    def style(token, fallback: Style | None = None) -> Style:
        return style_for_token(token) or fallback or Style()

    syntax_styles = {
        "comment": style(Token.Comment, Style(color="#75715E")),
        "string": style(Token.Literal.String, Style(color="#E6DB74")),
        "string.documentation": style(Token.Literal.String.Doc, Style(color="#E6DB74")),
        "keyword": style(Token.Keyword, Style(color="#F92672")),
        "keyword.operator": style(Token.Operator, Style(color="#F92672")),
        "conditional": style(Token.Keyword, Style(color="#F92672")),
        "repeat": style(Token.Keyword, Style(color="#F92672")),
        "exception": style(Token.Keyword, Style(color="#F92672")),
        "include": style(Token.Keyword, Style(color="#F92672")),
        "keyword.function": style(Token.Keyword, Style(color="#F92672")),
        "keyword.return": style(Token.Keyword, Style(color="#F92672")),
        "number": style(Token.Literal.Number, Style(color="#AE81FF")),
        "float": style(Token.Literal.Number.Float, Style(color="#AE81FF")),
        "class": style(Token.Name.Class, Style(color="#A6E22E")),
        "type": style(Token.Name.Builtin, Style(color="#A6E22E")),
        "type.class": style(Token.Name.Class, Style(color="#A6E22E")),
        "type.builtin": style(Token.Name.Builtin, Style(color="#F92672")),
        "variable.builtin": style(Token.Name.Builtin, Style(color="#F8F8F2")),
        "function": style(Token.Name.Function, Style(color="#A6E22E")),
        "function.call": style(Token.Name.Function, Style(color="#A6E22E")),
        "method": style(Token.Name.Function, Style(color="#A6E22E")),
        "method.call": style(Token.Name.Function, Style(color="#A6E22E")),
        "boolean": style(Token.Keyword.Constant, Style(color="#66D9EF", italic=True)),
        "constant.builtin": style(
            Token.Name.Constant, Style(color="#66D9EF", italic=True)
        ),
        "regex.operator": style(Token.Operator, Style(color="#F92672")),
        "tag": style(Token.Name.Tag, Style(color="#F92672")),
        "punctuation.bracket": style(Token.Punctuation, Style(color="#F8F8F2")),
        "punctuation.delimiter": style(Token.Punctuation, Style(color="#F8F8F2")),
        "punctuation.special": style(Token.Punctuation, Style(color="#F8F8F2")),
    }

    base_style = style(Token.Text, Style(color="#f8f8f2", bgcolor="#272822"))
    if base_style.bgcolor is None:
        base_style = base_style + Style(bgcolor="#272822")

    return TextAreaTheme(
        name=theme_name,
        base_style=base_style,
        gutter_style=Style(color="#90908a", bgcolor=base_style.bgcolor),
        cursor_style=Style(color=base_style.color, bgcolor="#f8f8f0"),
        cursor_line_style=Style(bgcolor="#3e3d32"),
        cursor_line_gutter_style=Style(color="#c2c2bf", bgcolor="#3e3d32", bold=True),
        bracket_matching_style=Style(bgcolor="#838889", bold=True),
        selection_style=Style(bgcolor="#65686a"),
        syntax_styles={k: v for k, v in syntax_styles.items() if v is not None},
    )


class RetroHeader(Header):
    def format_title(self) -> str:
        return super().format_title()


class SSHDialog(ModalScreen):
    CSS = """
        SSHDialog {
            align: center middle;      
        }

        Vertical {
            width: 60%;               
            height: auto;              
            max-height: 24;            
            border: double white;
            background: #0000AA;
            color: #AAAAAA;
            padding: 2;
            align: center middle;      
        }

        Input {
            margin: 1;
            border: tall white;
            background: #0000AA;
            color: #AAAAAA;
        }
        Button {
            background: green;          
            color: black;               
            border: heavy green;
            text-style: bold;          
            padding: 0 1;               
            height: 3;                
            align: center middle;     
            margin-left: 2;              
        }

        Button:hover,  Button:focus {
            background: yellow;           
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
                Button("Disconnect", id="disconnect"),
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
                    f"SSH Status: {'Connected' if getattr(self.app, 'remote_connected', False) else 'Disconnected'}",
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
            Horizontal(
                Button("Select Folder", id="select", disabled=not self.folders),
                Button("Cancel", id="cancel"),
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
        self.remote_connected = False
        self.remote_host = None
        self.remote_user = None
        self.remote_pwd = None
        self.ssh_creds = None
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
            if self.remote_connected:
                self.remote_connected = False
                self.remote_host = None
                self.remote_user = None
                self.remote_pwd = None
                self.ssh_creds = None
                self.update_ssh_status(False)
                self.notify("Đã ngắt kết nối SSH.", title="RetroCode")
            local_path = os.getcwd()
            self.notify(f"Mở thư mục hiện hành: {local_path}", title="RetroCode")
            await self.populate_explorer(local_path)
            self.update_ssh_status(False)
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
                self.notify("Đã ngắt kết nối SSH cũ.", title="RetroCode")

            creds = result
            self.notify("Connecting to SSH...", title="RetroCode")
            connected = connect_ssh(creds["host"], creds["user"], creds["pwd"])
            if not connected:
                self.notify(
                    "Kết nối SSH thất bại! Hãy cài sshpass nếu dùng mật khẩu.",
                    title="RetroCode",
                )
                self.update_ssh_status(False)
                return

            self.remote_connected = True
            self.remote_host = creds["host"]
            self.remote_user = creds["user"]
            self.remote_pwd = creds["pwd"]
            self.ssh_creds = creds
            self.notify(
                f"SSH tới {creds['user']}@{creds['host']} thành công!",
                title="RetroCode",
            )
            self.update_ssh_status(True, creds)
            clear_editor(self)
            self.current_file = None

            try:
                self.current_path = remote_pwd(
                    self.remote_host, self.remote_user, self.remote_pwd
                )
                await self.populate_explorer(self.current_path)
            except Exception as e:
                self.notify(f"Error accessing remote shell: {e}", title="RetroCode")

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
            if self.remote_connected:
                items = remote_listdir(
                    self.remote_host,
                    self.remote_user,
                    self.remote_pwd,
                    path,
                )
                for item, is_dir in sorted(items, key=lambda x: x[0]):
                    item_path = posixpath.join(path, item)
                    if is_dir:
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

                editor = self.query_one("#editor", TextArea)
                editor.load_text(content)

                self.current_file = path

        except Exception as e:
            self.notify(f"Error opening {path}: {e}", title="RetroCode")

    def on_tree_node_expanded(self, event: Tree.NodeExpanded) -> None:
        if event.node.data:
            if self.remote_connected:
                self.run_worker(self._load_remote_subfolders(event.node))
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

    async def _load_remote_subfolders(self, node) -> None:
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
            for item, is_dir in sorted(items, key=lambda x: x[0]):
                item_path = posixpath.join(path, item)
                if is_dir:
                    sub_node = node.add(item, data=item_path)
                    sub_node.allow_expand = True
                else:
                    file_node = node.add(item, data=item_path)
                    file_node.allow_expand = False
        except Exception as e:
            self.notify(f"Error loading remote subfolders: {e}", title="RetroCode")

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
        if self.remote_connected:
            self.remote_connected = False
            self.remote_host = None
            self.remote_user = None
            self.remote_pwd = None
            self.ssh_creds = None
            self.notify("Đã ngắt kết nối SSH cũ.", title="RetroCode")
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
                    language=None,
                    theme="monokai",
                    show_line_numbers=True,  # Có số dòng cho nó chuyên nghiệp
                    tab_behavior="indent",  # Chắc chắn phải thụt lề được
                    placeholder="/* Sẵn sàng lập trình cùng RetroCode... */",
                    id="editor",
                    soft_wrap=True,
                    highlight_cursor_line=True,
                )

                pygments_theme = create_pygments_text_area_theme()
                c_editor.register_theme(pygments_theme)
                c_editor.theme = pygments_theme.name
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
