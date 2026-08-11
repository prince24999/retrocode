# src/retrocode/app.py
"""Main RetroCode application class."""
import asyncio
import sys
import os
import json
import urllib.request
import posixpath
import shutil
import shlex
from pathlib import Path
from typing import Optional
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.events import MouseUp
from textual.widgets import (
    DirectoryTree,
    OptionList,
    Markdown,
    TextArea
)
from textual.widgets.option_list import Option
from textual.widgets.tree import TreeNode
from textual.widgets.directory_tree import DirEntry # Import for directory tree entries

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
from retrocode.ai_dialogs import AIConfigDialog
from retrocode.git_dialogs import GitDialog, GitCredentialsDialog
from retrocode.git_utils import GitCredentialsManager, inject_git_creds
from retrocode import config
from retrocode.utils import log_to_file
from retrocode.lsp_client import LSPClient
from retrocode.regextextarea import RegexTextArea, LSPRequest
from textual import work, on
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
    """Custom DirectoryTree supporting both Local and Remote SSH connections."""

    def __init__(self, path: str | Path, *args, **kwargs) -> None:
        self._initial_raw_path = str(path)
        super().__init__(Path(path) if not config.REMOTE_CONNECTED else path, *args, **kwargs)

    @work
    async def _load_directory(self, node):
        """Override data loading to let Textual wrap Workers and render UI."""
        if config.REMOTE_CONNECTED:
            # Get current node path
            if node.data and hasattr(node.data, "path"):
                remote_path = str(node.data.path)
            else:
                remote_path = str(node.data) if node.data else "/"

            print(f"[DEBUG RetroDirectoryTree] Loading directory for remote_path: {remote_path}", file=sys.stderr)

            try:
                # Run remote_listdir in a separate worker thread to avoid blocking main UI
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
                    content.append(remote_obj) # Return RemotePath directly, Textual will wrap in DirEntry
                
                print(f"[DEBUG RetroDirectoryTree] Prepared {len(content)} RemotePath objects", file=sys.stderr)

                # Return a list (iterable) for Textual to iterate and render
                return content

            except Exception as e:
                print(f"[DEBUG RetroDirectoryTree] Error in _load_directory: {e}", file=sys.stderr)
                self.app.notify(f"SSH Directory Sync Error: {e}", severity="error", title="RetroCode", timeout=3)
                return []
        else:
            # If Local, delegate to original logic and wait for worker result
            return await super()._load_directory(node).wait()

    def switch_to_remote(self, target_path: str) -> None:
        """Force the tree to switch to a secure SSH environment."""
        self.PATH = RemotePath
        remote_path_obj = RemotePath(target_path, is_dir=True)

        # Update widget path attribute
        self.path = remote_path_obj

        # Set minimum data for root node so Textual remains stable
        self.root.label = posixpath.basename(target_path) or target_path
        # Use Textual's standard DirEntry for compatibility (includes loaded attribute)
        self.root.data = DirEntry(remote_path_obj)

        # Call Textual's official reload to trigger directory scanning Worker
        self.reload()

class ChatInput(TextArea):
    """Custom TextArea for Chat input that handles Enter to send."""
    
    def on_key(self, event) -> None:
        """Handle key events for Enter."""
        # Detect plain Enter vs Shift+Enter
        # In most modern terminals, Shift+Enter is sent as a different sequence.
        # If it's just 'enter', we send. If it's something else, we let TextArea handle it.
        if event.key == "enter":
            self.app.run_worker(self.app.handle_chat_send())
            event.prevent_default()
            event.stop()
        elif event.key == "shift+enter":
            # Explicitly allow shift+enter to insert a newline
            self.action_insert_line_break()
            event.prevent_default()
            event.stop()

class RetroCode(App):
    """Main RetroCode application."""

    async def show_input_dialog(self, option: str):
        """Open InputDialog using push_screen_wait on the main loop."""
        base_path = config.CURRENT_DIR
        #self.notify(f"Creating {option} at {base_path}", title="RetroCode", timeout=3)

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
                self.notify(f"Created at {base_path}", timeout=3)
                await self.refresh_and_restore_explorer(target_path)
            else:
                error_msg = f"Error creating {option}! Exit code: {status} at {target_path}"
                self.notify(error_msg, severity="error", timeout=3)
                log_to_file(error_msg)
        except Exception as e:
            error_msg = f"System error creating {option}: {str(e)}"
            self.notify(error_msg, severity="error", timeout=3)
            log_to_file(error_msg)
            pass

    def action_toggle_menu(self) -> None:
        """Open menu (fixed as synchronous to avoid losing the menu)."""
        
        async def run_menu():
            # Wait for menu to close and get return result
            selected_option = await self.push_screen_wait(HamburgerMenu())

            if not selected_option:
                return

            if selected_option in ["New Folder", "New File"]:
                await self.show_input_dialog(selected_option)
            elif selected_option == "Git":
                await self.handle_git_workflow()
            elif selected_option == "Switch Local/SSH":
                #self.notify("Switching...", title="RetroCode")
                await self.handle_ssh_connection()
            elif selected_option == "Refresh Folder":
                await self.refresh_and_restore_explorer()
            elif selected_option == "AI Config":
                await self.push_screen_wait(AIConfigDialog())
            elif selected_option == "Set root folder":
                await self.action_set_root_folder()

        # Dispatch async flow into Textual worker
        self.run_worker(run_menu())

    async def action_set_root_folder(self) -> None:
        """Set current directory as LSP root and index."""
        target_dir = str(config.CURRENT_DIR)
        config.CURRENT_ROOT_FOLDER_LSP = target_dir

        if not self.remote_connected:
            language = "python"
            if self.current_file:
                ext = os.path.splitext(self.current_file)[1].lower()
                if ext in [".cpp", ".h", ".hpp", ".c", ".cc", ".cxx"]:
                    language = "cpp"
                elif ext == ".rs":
                    language = "rust"

            self.notify(f"LSP Root set to {target_dir}", title="RetroCode")
            self.notify(f"Starting LSP Server ({language}) for {target_dir}...", title="RetroCode")
            if self.lsp_client.start(target_dir, language):
                self.notify(f"LSP Server ({language}) is running (Local)", title="RetroCode")
                # If a file is already open, notify LSP
                if self.current_file:
                    self._notify_lsp_file_open(self.current_file, language=language)
            else:
                self.notify(f"Failed to start LSP Server ({language})", severity="error")
            return

        # Remote logic (existing pyright check/run)
        def lsp_worker():
            is_remote = self.remote_connected
            check_cmd = "which pyright"
            if not is_remote and os.name == 'nt':
                check_cmd = "where pyright"

            has_pyright = False
            if is_remote:
                from retrocode.connect import run_ssh
                res = run_ssh(self.remote_host, self.remote_user, self.remote_pwd, check_cmd)
                has_pyright = (res.returncode == 0)
            else:
                has_pyright = shutil.which("pyright") is not None

            if not has_pyright:
                msg = "pyright not found. Please install it on the system."
                self.notify(msg, severity="error", title="LSP Error")
                log_to_file(f"LSP Error: {msg}")
                return

            self.notify(f"LSP Indexing: {target_dir}", title="RetroCode")

            if is_remote or os.name != 'nt':
                quoted_dir = shlex.quote(target_dir)
            else:
                quoted_dir = f'"{target_dir}"'

            # Run pyright
            cmd = f"pyright {quoted_dir}"
            
            # We use a custom execution here to handle pyright exit codes specifically
            # pyright returns 1 if errors are found, which is 'normal' for indexing/checking
            if is_remote:
                from retrocode.connect import run_ssh
                result = run_ssh(self.remote_host, self.remote_user, self.remote_pwd, cmd)
            else:
                import subprocess
                result = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

            if result.returncode in [0, 1]:
                msg = "LSP: Indexing finished."
                if result.returncode == 1:
                    # Extract the summary line (usually the last line with "X errors, Y warnings")
                    output_lines = result.stdout.strip().splitlines()
                    summary = output_lines[-1] if output_lines else "Check log.txt for details"
                    msg += f" ({summary})"
                    log_to_file(f"LSP Indexing Result for {target_dir}:\n{result.stdout}")
                self.notify(msg, title="RetroCode", timeout=5)
            else:
                error_msg = result.stderr.strip() or result.stdout.strip() or f"Exit code {result.returncode}"
                self.notify(f"LSP Error: {error_msg}", severity="error", title="LSP Error")
                log_to_file(f"LSP Error: '{cmd}' -> {error_msg}")

        self.run_worker(lsp_worker, thread=True)

    async def handle_git_workflow(self, force_creds=False) -> None:
        """Manage Git credentials and show Git menu."""
        creds = GitCredentialsManager.load_credentials()
        
        if not creds or force_creds:
            result = await self.push_screen_wait(GitCredentialsDialog())
            if result:
                GitCredentialsManager.save_credentials(result["username"], result["token"])
                creds = result
            else:
                return

        action = await self.push_screen_wait(GitDialog())
        if not action:
            return

        if action == "Update Credentials":
            await self.handle_git_workflow(force_creds=True)
            return

        await self.handle_git_action(action, creds)

    async def handle_git_action(self, action: str, creds: dict) -> None:
        """Execute specific Git actions."""
        target_dir = str(config.CURRENT_DIR)
        username = creds["username"]
        token = creds["token"]

        if action == "Status":
            self.execute_git_command("git status -s", target_dir)
        elif action == "Init":
            self.execute_git_command("git init", target_dir)
            await self.refresh_and_restore_explorer()
        elif action == "Clone":
            url = await self.push_screen_wait(InputDialog("Git Repository URL"))
            if url:
                authed_url = inject_git_creds(url, username, token)
                # Clone into a subfolder with same name as repo by default
                self.execute_git_command(f"git clone {authed_url}", target_dir)
                await self.refresh_and_restore_explorer()
        elif action == "Add & Commit":
            msg = await self.push_screen_wait(InputDialog("Commit Message"))
            if msg is not None:
                commit_msg = msg.strip() or "updated"
                safe_msg = shlex.quote(commit_msg)
                self.execute_git_command(f"git add . && git commit -m {safe_msg}", target_dir)
        elif action == "Add, Commit & Push":
            msg = await self.push_screen_wait(InputDialog("Commit Message (Full Sync)"))
            if msg is not None:
                commit_msg = msg.strip() or "updated"
                safe_msg = shlex.quote(commit_msg)
                self.execute_git_command(f"git add . && git commit -m {safe_msg} && git push", target_dir)
        elif action == "Push (Only)":
            self.execute_git_command("git push", target_dir)
        elif action == "Set Remote":
            url = await self.push_screen_wait(InputDialog("Remote URL (HTTPS)"))
            if url:
                authed_url = inject_git_creds(url, username, token)
                self.execute_git_command(f"git remote add origin {authed_url} || git remote set-url origin {authed_url}", target_dir)
        elif action == "Pull":
            # For Pull/Push, we might need to update the remote URL if it doesn't have creds
            # Simple approach: just try pull, if it fails, user might need to set remote manually
            # Advanced: git remote set-url origin <authed_url>
            self.execute_git_command("git pull", target_dir)
        elif action == "Push":
            self.execute_git_command("git push", target_dir)

    def execute_git_command(self, cmd: str, cwd: str):
        """Run git command via CommandFactory."""
        # Ensure we are in the right directory
        full_cmd = f"cd {shlex.quote(cwd)} && {cmd}"
        self.notify(f"Running: {cmd}", title="Git")
        
        def run():
            CommandFactory.execute(full_cmd, self)
            
        self.run_worker(run, thread=True)

    def compose(self) -> ComposeResult:
        """Compose the application layout."""
        yield OptionList(id="completion_menu")
        with Vertical(id="main_layout"):
            yield RetroHeader(show_clock=True)
            yield RetroToolbar()
            with Horizontal(id="center_layout"):
                with Vertical(id="explorer_panel"):
                    dtree = RetroDirectoryTree(config.BASE_DIR, id="directory_tree")
                    dtree.styles.height = "1fr"
                    dtree.border_title = "Local"
                    yield dtree

                c_editor = RegexTextArea.code_editor(
                    language="python",
                    # theme="monokai",
                    show_line_numbers=True,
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

                with Vertical(id="chat_panel"):
                    yield Markdown("Gemini is ready. Type your question below.", id="chat_viewer")
                    with Vertical(id="chat_input_area"):
                        yield ChatInput(id="chat_input", show_line_numbers=False)
                        yield SmallButton("Send", id="chat_send")
            
            yield RetroToolbar(id="footer_toolbar")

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
        self.lsp_client = LSPClient(app=self)
        self._last_completion_items = []
        self.last_lsp_request_id = -1
        self.chat_history = []

    def on_ready(self) -> None:
        """Handle ready event."""

        dtree = self.query_one("#directory_tree", DirectoryTree)
        dtree.focus()
        self.run_worker(self._startup)

    async def _startup(self) -> None:
        """Run only once at application startup."""
        dtree = self.query_one("#directory_tree", DirectoryTree)
        dtree.set_class(True, "env-local")
        dtree.set_class(False, "env-ssh")
        try:
            dtree.focus()
        except Exception:
            pass

        # Load path only once at app opening
        await dtree.watch_path()

        # Called SSH Dialog independently
        #await self.handle_ssh_connection()

    async def handle_ssh_connection(self) -> None:
        """Dedicated function to handle SSH open/close/disconnect and Tree environment switching."""
        result = await self.push_screen_wait(SSHDialog())
        if not result:
            return

        dtree = self.query_one("#directory_tree", RetroDirectoryTree)

        # ACTION: DISCONNECT -> BACK TO LOCAL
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

            # Update global config to LOCAL
            config.REMOTE_CONNECTED = False
            config.CURRENT_DIR = config.BASE_DIR

            self.notify(f"Opening local directory: {config.BASE_DIR}", title="RetroCode")

            clear_editor(self)
            self.current_file = None

            # Reset tree to local root and reload
            dtree.PATH = pathlib.Path
            dtree.path = config.BASE_DIR
            dtree.border_title = "Local"

            dtree.set_class(True, "env-local")
            dtree.set_class(False, "env-ssh")
            return

        # ACTION: CONNECT -> SWITCH TO SSH REMOTE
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

            # Check Sudoer privileges to decide Root directory
            self.is_sudoer = check_is_sudoer(
                self.remote_host, self.remote_user, self.remote_pwd)

            # Determine target directory:
            # - Sudoer: load root '/'
            # - Regular user: load home '~' via remote_pwd from connect.py
            if self.is_sudoer:
                self.notify(f"SSH successful! User {creds['user']} has SUDO privileges 🔥", title="RetroCode")
                target_path = "/"
            else:
                self.notify(f"SSH successful! User {creds['user']} is a regular user 🔒", title="RetroCode")
                target_path = remote_pwd(self.remote_host, self.remote_user, self.remote_pwd)

            # Update global config to REMOTE
            config.REMOTE_CONNECTED = True
            config.CURRENT_DIR = target_path
            dtree.border_title = "SSH"

            clear_editor(self)
            self.current_file = None

            # Crucial: assign new path, RetroDirectoryTree will detect config.REMOTE_CONNECTED for SSH scanning
            try:
                dtree.switch_to_remote(target_path)
            except Exception as e:
                self.notify(f"Error accessing remote shell: {e}", title="RetroCode", timeout=3)
        
        is_remote = config.REMOTE_CONNECTED
        dtree.set_class(is_remote, "env-ssh")
        dtree.set_class(not is_remote, "env-local")

    def on_directory_tree_file_selected(self, event: DirectoryTree.FileSelected) -> None:
        file_path = str(event.path) # Ensure path is a string
        self.current_file = file_path
        config.CURRENT_FILE_OPEN = file_path

        # Hide completion menu if switching files
        self.query_one("#completion_menu", OptionList).display = False

        # Language Detection
        ext = os.path.splitext(file_path)[1].lower()
        if ext in [".cpp", ".h", ".hpp", ".c", ".cc", ".cxx"]:
            language = "cpp"
        elif ext == ".rs":
            language = "rust"
        else:
            language = "python"

        # Get parent directory to update config
        if config.REMOTE_CONNECTED:
            dir_path = posixpath.dirname(file_path)
        else:
            dir_path = str(Path(file_path).parent)

        config.CURRENT_DIR = dir_path
        #self.notify(f"Directory: {config.CURRENT_DIR}", title="RetroCode")

        try:
            # Read file content based on current environment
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
                
                # Notify LSP if running locally
                if not self.remote_connected:
                    # Use stored root if available, else use parent directory
                    root_to_use = config.CURRENT_ROOT_FOLDER_LSP or config.CURRENT_DIR

                    # Start LSP for the correct language if needed
                    self.lsp_client.start(root_to_use, language)
                    self._notify_lsp_file_open(file_path, content, language)

            editor = self.query_one("#editor", RegexTextArea)
            editor.language = language
            editor.load_text(content)
            editor.focus()
            
            # Set editor title to filename
            if config.REMOTE_CONNECTED:
                filename = posixpath.basename(file_path)
            else:
                filename = os.path.basename(file_path)
            editor.border_title = filename
        except Exception as e:
            error_msg = f"Cannot read file {file_path}: {str(e)}"
            self.notify(error_msg, severity="error", timeout=3)
            log_to_file(error_msg)

    def _notify_lsp_file_open(self, file_path, content=None, language="python"):
        if not self.lsp_client.process:
            return
        
        if content is None:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
            except:
                return

        self.lsp_client.send_notification("textDocument/didOpen", {
            "textDocument": {
                "uri": f"file://{os.path.abspath(file_path)}",
                "languageId": language,
                "version": 1,
                "text": content
            }
        })

    @on(LSPRequest)
    def handle_lsp_completion(self, event: LSPRequest):
        if not self.lsp_client.process or self.remote_connected:
            return

        def send_request():
            if not self.current_file:
                return
            
            editor = self.query_one("#editor", RegexTextArea)
            location = editor.cursor_location
            file_uri = f"file://{os.path.abspath(self.current_file)}"
            
            import time
            version = int(time.time())

            # Sync current editor content
            self.lsp_client.send_notification("textDocument/didChange", {
                "textDocument": {
                    "uri": file_uri,
                    "version": version
                },
                "contentChanges": [{"text": editor.text}]
            })

            # Send completion request and store the request ID
            self.last_lsp_request_id = self.lsp_client.send_request("textDocument/completion", {
                "textDocument": {"uri": file_uri},
                "position": {"line": location[0], "character": location[1]}
            })

        self.call_after_refresh(send_request)

    def get_cursor_screen_coords(self) -> tuple[int, int]:
        """Trả về tọa độ (x, y) tuyệt đối của con trỏ trên màn hình."""
        editor = self.query_one("#editor", RegexTextArea)
        # Sử dụng thuộc tính cursor_screen_offset của TextArea để lấy tọa độ chính xác
        # kể cả khi có soft-wrap.
        offset = editor.cursor_screen_offset
        return offset.x, offset.y

    @on(LSPClient.Response)
    def on_lsp_response(self, event: LSPClient.Response):
        """Handle incoming LSP response to show completion menu."""
        response_id = event.data.get("id")

        # Filter stale results: only show if this is the response to our LAST request
        if response_id != self.last_lsp_request_id:
            # log_to_file(f"LSP: Ignoring stale response {response_id} (current: {self.last_lsp_request_id})")
            return

        res_data = event.data.get("result")
        if not res_data:
            return
            
        items = []
        if isinstance(res_data, list):
            items = res_data
        elif isinstance(res_data, dict):
            items = res_data.get("items", [])
            
        if not items:
            self.query_one("#completion_menu", OptionList).display = False
            return
            
        self._last_completion_items = items
        menu = self.query_one("#completion_menu", OptionList)
        menu.clear_options()
        for item in items[:50]: # Show top 50
            label = item.get("label", "???")
            menu.add_option(Option(label))
            
        # Vị trí con trỏ trên màn hình
        cursor_x, cursor_y = self.get_cursor_screen_coords()
        
        # Lấy kích thước màn hình terminal
        screen_w = self.size.width
        screen_h = self.size.height
        
        # Kích thước menu theo CSS: width=30, max-height=10.
        # Lưu ý: max-height bao gồm cả border.
        menu_w = 40
        menu_h = min(len(items) + 2, 10)
        
        # 1. Kiểm tra tràn lề phải
        if cursor_x + menu_w > screen_w:
            target_x = max(0, screen_w - menu_w)
        else:
            target_x = cursor_x
            
        # 2. Kiểm tra tràn lề dưới (Flip logic)
        # Sử dụng ngưỡng 60% màn hình để quyết định lật menu lên trên
        # Điều này giúp tránh việc tính toán menu_h bị sai lệch
        if cursor_y > screen_h * 0.6:
            # Hiển thị PHÍA TRÊN con trỏ
            target_y = max(0, cursor_y - menu_h)
        else:
            # Hiển thị PHÍA DƯỚI con trỏ
            target_y = cursor_y + 1
            
        menu.styles.offset = (target_x, target_y)
        menu.display = True

    @on(LSPClient.Ready)
    def on_lsp_ready(self, event: LSPClient.Ready):
        """When LSP is ready, ensure the current file is opened in the server."""
        if self.current_file:
            log_to_file(f"LSP Ready ({event.language}): Re-syncing current file {self.current_file}")
            # Get current content from editor
            editor = self.query_one("#editor", RegexTextArea)
            self._notify_lsp_file_open(self.current_file, editor.text, language=event.language)

    @on(OptionList.OptionSelected, "#completion_menu")
    def on_completion_selected(self, event: OptionList.OptionSelected):
        """Insert selected completion item into editor, replacing current word prefix."""
        item_index = event.option_index
        editor = self.query_one("#editor", RegexTextArea)
        if item_index < len(self._last_completion_items):
            item = self._last_completion_items[item_index]
            insert_text = item.get("insertText") or item.get("label")
            
            # Find the start of the word we're currently typing to replace it
            line_no, col = editor.cursor_location
            line_content = editor.document.get_line(line_no)
            
            # Look backwards from cursor to find word start
            start_col = col
            while start_col > 0 and (line_content[start_col-1].isalnum() or line_content[start_col-1] == "_"):
                start_col -= 1
            
            # Select the prefix and replace it
            if start_col < col:
                editor.selection = Selection((line_no, start_col), (line_no, col))
                editor.delete((line_no, start_col), (line_no, col))

            editor.insert(insert_text)
            
        menu = self.query_one("#completion_menu", OptionList)
        menu.display = False
        editor.focus()

    def on_lsp_request(self, event: LSPRequest):
        # Fallback
        pass

    def on_directory_tree_directory_selected(self, event: DirectoryTree.DirectorySelected) -> None:
        config.CURRENT_DIR = event.path
        #self.notify(f"Directory: {config.CURRENT_DIR}", title="RetroCode")

    def find_node_by_path(self, dtree: DirectoryTree, path: Path) -> Optional[TreeNode]:
        """Traverse tree to find node where node.data.path == path."""
        to_check = [dtree.root]
        while to_check:
            node = to_check.pop()
            if node.data and getattr(node.data, "path", None) == path:
                return node
            # Extend check list with children
            to_check.extend(node.children)
        return None

    async def refresh_and_restore_explorer(self, target_path: str | None = None):
        """Option 1: Lock processing thread, wait for Textual Worker to fully complete."""
        dtree = self.query_one("#directory_tree", DirectoryTree)
        parent_path = dtree.PATH(config.CURRENT_DIR)

        node = self.find_node_by_path(dtree, parent_path)
        if node is None:
            await dtree.reload_node(dtree.root)
            return

        # reload_node returns an AwaitComplete object
        worker = dtree.reload_node(node)

        # LOCK HERE: Wait for Textual to finish loading from disk
        await worker

        # UI actions once worker completes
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
        self.query_one("#completion_menu").can_focus = False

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

                self.notify("Pasted & Highlighted", title="RetroCode")
            else:
                self.notify(
                    "Cannot Paste! Clipboard empty or SSH environment missing X11/xauth.",
                    severity="warning",
                    title="RetroCode"
                )
        except Exception as e:
            self.notify(f"Error: {str(e)}", severity="error", timeout=3)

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
                    "Cannot Copy! Please check xauth/X11 Forwarding configuration.",
                    severity="error",
                    title="RetroCode"
                )
        else:
            self.notify("Select text first!", severity="warning")

    def action_ssh(self) -> None:
        """Ctrl+F11 calls Dialog handler directly, bypassing dtree.watch_path()."""
        self.run_worker(self.handle_ssh_connection)

    def action_ask_ai(self) -> None:
        """Toggle Gemini Chat panel and resize layout."""
        panel = self.query_one("#chat_panel")
        explorer = self.query_one("#explorer_panel")
        editor = self.query_one("#editor")

        if panel.display:
            # Hiding Chat
            panel.display = False
            editor.focus()
        else:
            # Showing Chat
            explorer.display = False  # Hide tree as requested
            panel.display = True
            panel.border_title = "Gemini"
            self.query_one("#chat_input").focus()

    async def handle_chat_send(self) -> None:
        """Process chat input and fetch Gemini response with streaming."""
        input_area = self.query_one("#chat_input", TextArea)
        prompt = input_area.text.strip()

        if not prompt:
            self.notify("Please enter a question!", severity="warning")
            return

        config_path = os.path.join(os.path.dirname(__file__), "ai_config.json")
        if not os.path.exists(config_path):
            self.notify("AI config missing!", severity="error")
            return

        try:
            with open(config_path, "r") as f:
                ai_config = json.load(f)
        except Exception as e:
            self.notify(f"Load config error: {e}", severity="error")
            return

        api_key = ai_config.get("api_key")
        model = ai_config.get("model")
        if not api_key or not model:
            self.notify("Invalid AI config!", severity="error")
            return

        # Add user message to history
        self.chat_history.append({"role": "user", "text": prompt})
        
        # Add "thinking" AI message slot
        self.chat_history.append({"role": "ai", "text": "*Gemini thinking ...*" })
        await self._update_chat_viewer()
        
        input_area.text = "" # Clear input

        def do_stream_call():
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse&key={api_key}"
            payload = {
                "contents": [{
                    "parts": [{"text": prompt}]
                }]
            }
            try:
                data = json.dumps(payload).encode("utf-8")
                req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req) as response:
                    for line in response:
                        decoded = line.decode("utf-8").strip()
                        if not decoded.startswith("data: "):
                            continue
                        
                        chunk_json = decoded[6:]
                        try:
                            chunk = json.loads(chunk_json)
                            if "candidates" in chunk:
                                text = chunk["candidates"][0]["content"]["parts"][0].get("text", "")
                                if text:
                                    self.call_from_thread(self._append_chat_chunk, text)
                        except json.JSONDecodeError:
                            continue
            except Exception as e:
                self.call_from_thread(self.notify, f"Stream error: {str(e)}", severity="error")
            finally:
                # Automatically refocus input when stream ends
                self.call_from_thread(self.query_one("#chat_input").focus)

        self.run_worker(do_stream_call, thread=True)

    def _append_chat_chunk(self, text: str) -> None:
        """Appends text chunk to the latest AI message and refreshes UI."""
        if self.chat_history and self.chat_history[-1]["role"] == "ai":
            # If it's the first real chunk, clear the "thinking" placeholder
            if self.chat_history[-1]["text"] == "*Gemini thinking ...*":
                self.chat_history[-1]["text"] = ""
                
            self.chat_history[-1]["text"] += text
            # Schedule async update from this sync method
            self.run_worker(self._update_chat_viewer())

    async def _update_chat_viewer(self):
        """Update the Markdown viewer with the full chat history."""
        viewer = self.query_one("#chat_viewer", Markdown)
        
        full_markdown = ""
        for msg in self.chat_history:
            if msg["role"] == "user":
                full_markdown += f"### 👤 You\n{msg['text']}\n\n---\n\n"
            else:
                full_markdown += f"### 🤖 Gemini\n{msg['text']}\n\n---\n\n"
        
        await viewer.update(full_markdown)
        # Scroll to bottom after layout refresh
        self.call_after_refresh(lambda: viewer.scroll_end(animate=False))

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
            self.notify(error_msg, title="RetroCode", severity="error", timeout=3)
            log_to_file(error_msg)

    def action_open_explorer(self) -> None:
        """Toggle explorer panel visibility."""
        panel = self.query_one("#explorer_panel")
        editor = self.query_one("#editor")

        if panel.display:
            panel.display = False
            editor.focus()
        else:
            panel.display = True
            # CRITICAL: Find correct DirectoryTree widget INSIDE panel to focus
            try:
                dtree = self.query_one("#directory_tree")
                dtree.focus()
            except Exception:
                panel.focus()  # Fallback if dtree not found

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
        elif event.button.id == "chat_send":
            self.run_worker(self.handle_chat_send())
