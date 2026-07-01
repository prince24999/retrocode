# src/retrocode/main.py
from os import path
import os
from platform import node
import posixpath
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets.text_area import Selection
import shutil
import subprocess
from textual.widgets import (
    Header,
    Footer,
    Input,
    Button,
    Static,
    ListView,
    ListItem,
    Tree,
)
from textual.containers import Container, Vertical, Horizontal
from retrocode.connect import (
    connect_ssh,
    remote_pwd,
    remote_listdir,
    remote_read_file,
    remote_write_file,
)
from textual.events import MouseEvent, MouseUp
import pyperclip
from retrocode.regextextarea import RegexTextArea, make_regex_theme
from retrocode.retrotoolbar import RetroToolbar
from retrocode.small_button import SmallButton

class ClickableLabel(Static):
    def on_click(self, event):
        self.app.notify("Up One Level Folder clicked!", title="RetroCode")
        
        if self.app.current_path and self.app.current_path != "/":
            # Determine path module based on connection type
            if self.app.remote_connected:
                import posixpath as path_mod
            else:
                import os.path as path_mod

            parent_path = path_mod.dirname(self.app.current_path)
            if not parent_path or parent_path == "":
                parent_path = "/"
                
            #self.app.run_worker(self.app.populate_explorer(parent_path))
            self.app.run_worker(lambda: self.app.populate_explorer(parent_path))
            self.app.current_path = parent_path
            
def clear_editor(app: App) -> None:
    try:
        editor = app.query_one("#editor", RegexTextArea)
        editor.load_text("")  
    except Exception as e:
        app.notify(f"Error clearing editor: {e}", title="RetroCode")

# =====================================================================
# ĐẶT HAI HÀM HELPER Ở ĐÂY (NGOÀI CLASS) ĐỂ CÁC METHOD BÊN TRONG ĐỀU GỌI ĐƯỢC
# =====================================================================
def safe_copy(text: str) -> bool:
    """Sao chép an toàn, tự nhận diện Termux hoặc Fallback nếu thiếu X11/Wayland"""
    # 1. Nếu đang chạy local trực tiếp trên Termux
    if "TERMUX_VERSION" in os.environ and shutil.which("termux-clipboard-set"):
        try:
            subprocess.run(["termux-clipboard-set"], input=text, text=True, check=True)
            return True
        except Exception:
            pass
            
    # 2. Chạy trên Linux thông thường (hoặc qua SSH có X11)
    try:
        pyperclip.copy(text)
        return True
    except (pyperclip.PyperclipException, FileNotFoundError):
        return False

def safe_paste() -> str:
    """Dán an toàn, tự nhận diện Termux hoặc Fallback"""
    # 1. Nếu đang chạy local trực tiếp trên Termux
    if "TERMUX_VERSION" in os.environ and shutil.which("termux-clipboard-get"):
        try:
            result = subprocess.run(["termux-clipboard-get"], capture_output=True, text=True, check=True)
            return result.stdout
        except Exception:
            pass

    # 2. Chạy trên Linux thông thường (hoặc qua SSH có X11)
    try:
        return pyperclip.paste()
    except (pyperclip.PyperclipException, FileNotFoundError):
        return ""
# =====================================================================

class RetroHeader(Header):
    def format_title(self) -> str:
        return super().format_title()


class SSHDialog(ModalScreen):
    CSS = """
    SSHDialog {
        align: center middle;      
    }

    SSHDialog > Vertical {
        width: 40;  /* Cố định bề rộng hợp lý cho form */
        height: 20;              
        border: double white;
        background: #0000AA;
        color: #AAAAAA;
        padding: 1 2;
        align: center middle;      
    }

    .title {
        text-align: center;
        text-style: bold;
        margin-bottom: 1;
    }

    Input {
        margin: 0 0 1 0;
        border: tall white;
        background: #0000AA;
        color: #AAAAAA;
    }

    /* Chia đều 50% cho User và Password trên cùng một hàng */
    .half {
        width: 50fr;
    }

    /* Hàng chứa các nút bấm */
    .actions-row {
        height: auto;
        align: center middle;
        margin-top: 1;
    }

    Button {
        background: green;          
        color: black;              
        border: heavy green;
        text-style: bold;          
        padding: 0 1;              
        height: 3;                
        margin: 0 1;              
    }

    Button:hover, Button:focus {
        background: yellow;           
        color: black;
        border: heavy yellow;
    }
    """

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static("SSH Connection", classes="title"),
            SmallButton("Disconnect Current", id="disconnect"),  
            Input(placeholder="Host", value="m.tail8b0403.ts.net", id="host"),
            
            Horizontal(
                Input(placeholder="User", value="vp", id="user", classes="half"),
                Input(placeholder="Password", password=True, value="0236", id="password", classes="half"),
                classes="row"
            ),      
            SmallButton("Connect", id="connect"),
            SmallButton("Cancel", id="cancel"),   
            # Horizontal(
                
            #     classes="actions-row"
            # )
        )

    # --- QUẢN LÝ TẬP TRUNG TẤT CẢ SỰ KIỆN TRÊN SMALLBUTTON ---
    def on_small_button_pressed(self, event: SmallButton.Pressed) -> None:
        button_id = event.button.id
        
        if button_id == "connect":
            host = self.query_one("#host", Input).value
            user = self.query_one("#user", Input).value
            pwd = self.query_one("#password", Input).value
            self.dismiss({"action": "connect", "host": host, "user": user, "pwd": pwd})

        if button_id == "disconnect":
            self.dismiss({"action": "disconnect"})
        if button_id == "cancel":
            self.dismiss(None)

            
       

    # def on_button_pressed(self, event: Button.Pressed) -> None:
    #     if event.button.id == "connect":
    #         host = self.query_one("#host", Input).value
    #         user = self.query_one("#user", Input).value
    #         pwd = self.query_one("#password", Input).value
    #         self.dismiss({"action": "connect", "host": host, "user": user, "pwd": pwd})
    #     # elif event.button.id == "disconnect":
    #     #     self.dismiss({"action": "disconnect"})
    #     else:
    #         self.dismiss(None)


class FolderDialog(ModalScreen):
    def __init__(self, folders: list[str]):
        super().__init__()
        self.folders = folders

    def compose(self) -> ComposeResult:
        yield Vertical(
            Container(
                Static(
                    f"SSH Status: {'Connected' if getattr(self.app, 'remote_connected', False) else 'Disconnected'}",
                    classes="ssh_status",
                ),
                Static("Select Project Folder", classes="title"),
            ),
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
        self.is_sudoer = False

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
                self.is_sudoer = False
                self.update_ssh_status(False)
                self.notify("Disconnected from SSH.", title="RetroCode")
            #local_path = os.getcwd()
            #self.notify(f"Opening current directory: {local_path}", title="RetroCode")
            #self.current_path = local_path
            #await self.populate_explorer(local_path)            
            #self.update_ssh_status(False)
            
            # Trường hợp 1: Thử lấy root / của Local
            try:
                local_path = "/"
                os.listdir(local_path) # Test xem có quyền đọc thư mục này không
            except Exception:
                # Trường hợp 2: Fallback về thư mục hiện tại (home/pwd) của user nếu lỗi
                local_path = os.getcwd()

            self.notify(f"Opening local directory: {local_path}", title="RetroCode")
            self.current_path = local_path
            await self.populate_explorer(local_path)
            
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
            
            from retrocode.connect import check_is_sudoer
            self.is_sudoer = check_is_sudoer(self.remote_host, self.remote_user, self.remote_pwd)
            
            if self.is_sudoer:
                self.notify(f"SSH successful! User {creds['user']} has SUDO privileges 🔥", title="RetroCode")
            else:
                self.notify(f"SSH successful! User {creds['user']} is a regular user 🔒", title="RetroCode")
            
            self.update_ssh_status(True, creds)
            clear_editor(self)
            self.current_file = None

            #try:
            #    self.current_path = "/"
            #    await self.populate_explorer(self.current_path)
            #except Exception as e:
            #    self.notify(f"Error accessing remote shell: {e}", title="RetroCode")
            
            try:
                # Trường hợp 1: Thử nạp thư mục root / của server trước
                try:
                    self.current_path = "/"
                    # Thử listdir xem có lỗi không
                    remote_listdir(self.remote_host, self.remote_user, self.remote_pwd, self.current_path)
                except Exception:
                    # Trường hợp 2: Nếu bị chặn/lỗi quyền, lấy thư mục Home (pwd) của User SSH
                    self.current_path = remote_pwd(self.remote_host, self.remote_user, self.remote_pwd)
                
                await self.populate_explorer(self.current_path)
            except Exception as e:
                self.notify(f"Error accessing remote shell: {e}", title="RetroCode")
                
    async def populate_explorer(self, path: str) -> None:
        try:
            tree = self.query_one("#explorer", Tree)
            tree.clear()

            root = tree.root
            root.label = f"{path}"
            root.data = path
            root.allow_expand = True

            if self.remote_connected:
                items = remote_listdir(
                    self.remote_host,
                    self.remote_user,
                    self.remote_pwd,
                    path,
                )
                for item, is_dir in sorted(items, key=lambda x: x[0])[:300]:
                    item = item.replace("\0", "").strip()
                    if not item:
                        continue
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
            self._handle_tree_node(node)
        

    def on_mouse_up(self, event: MouseUp) -> None:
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
            #self.current_path = path 
            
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
            self.notify(f"Error loading remote subfolders: {e}", title="RetroCode")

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
        if event.key == "f7":
            self.action_retro_paste()
            event.stop()
            event.prevent_default()

    def on_text_area_changed(self, event: RegexTextArea.Changed) -> None:
        event.control.scroll_cursor_visible()

    def on_mount(self):
        self.query_one("#editor").focus()

    RegexTextArea.BINDINGS.append(
        Binding("f7", "retro_paste", "Paste", priority=True, show=True)
    )

    def action_retro_paste(self) -> None:
        try:
            editor = self.query_one("#editor", RegexTextArea)
            # Thay vì gọi trực tiếp pyperclip, ta dùng hàm an toàn mới tạo
            pasted_text = safe_paste()

            if pasted_text:
                if not editor.selection.is_empty:
                    editor.delete(editor.selection.start, editor.selection.end)

                start_pos = editor.cursor_location
                editor.insert(pasted_text)
                end_pos = editor.cursor_location

                from textual.widgets.text_area import Selection
                editor.selection = Selection(start_pos, end_pos)
                editor.scroll_cursor_visible()

                self.notify("Pasted & Highlight", title="RetroCode")
            else:
                # Nếu không lấy được text (hoặc do SSH chặn clipboard)
                self.notify(
                    "Không thể Paste! Bộ nhớ rỗng hoặc môi trường SSH thiếu X11/xauth.", 
                    severity="warning",
                    title="RetroCode"
                )
        except Exception as e:
            self.notify(f"Error: {str(e)}", severity="error")

    def action_copy(self) -> None:
        editor = self.query_one("#editor", RegexTextArea)
        if not editor.selection.is_empty:
            copied_text = editor.selected_text
            
            # Thay thế bằng safe_copy
            success = safe_copy(copied_text)
            
            if success:
                self.notify(f"Copied: {copied_text[:20]}...", title="RetroCode")
            else:
                self.notify(
                    "Không thể Copy! Vui lòng kiểm tra cấu hình xauth/X11 Forwarding.", 
                    severity="error", 
                    title="RetroCode"
                )
        else:
            self.notify("Select text first!", severity="warning")    

    def on_descendant_focus(self) -> None:
        try:
            self.query_one(Footer).refresh()
        except:
            pass

    def action_ssh(self) -> None:
        self.run_worker(self._startup)

    def action_ask_ai(self) -> None:
        self.notify("Calling Gemini...", title="RetroAI")
    
    def action_save(self) -> None:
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
            self.notify(f"Error saving {self.current_file}: {e}", title="RetroCode")

    def action_open(self) -> None:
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
        self.notify("Opening terminal (not implemented)", title="RetroCode")

    def action_quit(self) -> None:
        if self.remote_connected:
            self.remote_connected = False
            self.remote_host = None
            self.remote_user = None
            self.remote_pwd = None
            self.ssh_creds = None
            self.notify("Disconnected from old SSH connection.", title="RetroCode")
        self.notify("Exiting application...", title="RetroCode")
        self.exit()

    def compose(self) -> ComposeResult:
        with Vertical():
            yield RetroHeader(show_clock=True) 
            yield RetroToolbar()
            with Horizontal():
                with Vertical(id="explorer_panel"):
                    #yield ClickableLabel("⬆ Up One Lv Folder", id="upfolder")
                    tree = Tree("Project Explorer", id="explorer")
                    tree.styles.height = "1fr"
                    yield tree
                    
                c_editor = RegexTextArea.code_editor(
                    language="python",
                    theme="monokai",
                    show_line_numbers=False,  
                    tab_behavior="indent",
                    placeholder="/* RetroCode... */",
                    id="editor",
                    soft_wrap=True,
                    highlight_cursor_line=True,
                )
                regex_theme = make_regex_theme()
                c_editor.register_theme(regex_theme)
                c_editor.theme = regex_theme.name
                c_editor._bindings.bind("f7", "retro_paste", description="Paste")
                setattr(c_editor, "action_retro_paste", self.action_retro_paste)
                yield c_editor

    def update_ssh_status(self, connected: bool, creds=None):
        self.ssh_creds = creds if connected and creds else None
        try:
            header = self.query_one(RetroHeader)
            header.update(header.format_title())
        except Exception:
            pass

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "explorer_toggle":
            tree = self.query_one("#explorer", Tree)
            tree.display = not tree.display  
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
                
def main():
    app = RetroCode()
    app.run()

if __name__ == "__main__":
    main()
