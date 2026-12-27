# src/retrocode/lsp_client.py
import subprocess
import json
import threading
import sys
import os
from textual.message import Message
from retrocode.utils import log_to_file

class LSPClient:
    class Response(Message):
        def __init__(self, data):
            super().__init__()
            self.data = data

    class Ready(Message):
        """Emitted when LSP is fully initialized and ready to receive requests."""
        def __init__(self, language: str):
            super().__init__()
            self.language = language

    def __init__(self, app=None):
        self.app = app
        self.process = None
        self.reader_thread = None
        self._id_counter = 0
        self._initialize_id = -1
        self.root_uri = ""
        self.current_language = None
        self._restart_count = 0
        self._max_restarts = 3
        self._root_dir = ""
        self.is_ready = False
        self._message_queue = [] # Queue for requests/notifications before ready

    def start(self, root_dir: str, language: str = "python", is_restart: bool = False):
        if not is_restart:
            self._restart_count = 0 # Reset count on manual start
        
        if self.process:
            if self.current_language == language and not is_restart:
                return True # Already running for this language
            self.stop()

        self.is_ready = False
        self._message_queue = []
        self._root_dir = root_dir
        self._id_counter = 0 # Reset ID for new server
        self.root_uri = f"file://{os.path.abspath(root_dir)}"
        self.current_language = language
        
        import shutil
        cmd = []
        if language == "python":
            # Try to find pylsp first (usually better integrated with venv)
            if shutil.which("pylsp"):
                cmd = ["pylsp"]
            elif shutil.which("pyright"):
                cmd = ["pyright", "--langserver"]
            else:
                log_to_file("LSP Error: Neither 'pylsp' nor 'pyright' found for Python.")
                return False
        elif language == "cpp":
            # Check common paths for clangd on Windows if not in PATH
            clangd_path = shutil.which("clangd")
            if not clangd_path and os.name == 'nt':
                common_paths = [
                    r"C:\Program Files\LLVM\bin\clangd.exe",
                    r"C:\Program Files (x86)\LLVM\bin\clangd.exe",
                ]
                for p in common_paths:
                    if os.path.exists(p):
                        clangd_path = p
                        break
            
            if clangd_path:
                cmd = [clangd_path]
            elif shutil.which("ccls"):
                cmd = ["ccls"]
            else:
                msg = "LSP Error: C++ Language Server (clangd or ccls) not found. Please install LLVM/clangd."
                log_to_file(msg)
                if self.app:
                    self.app.notify(msg, severity="error", title="LSP Support", timeout=10)
                return False
        elif language == "rust":
            if shutil.which("rust-analyzer"):
                cmd = ["rust-analyzer"]
            else:
                msg = "LSP Error: rust-analyzer not found. Please install it (e.g., rustup component add rust-analyzer)."
                log_to_file(msg)
                if self.app:
                    self.app.notify(msg, severity="error", title="LSP Support", timeout=10)
                return False
        else:
            log_to_file(f"LSP Error: Unsupported language '{language}'")
            return False
        
        try:
            self.process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                bufsize=0
            )
            
            self.reader_thread = threading.Thread(target=self._read_loop, daemon=True)
            self.reader_thread.start()
            
            # Initialize LSP
            initialize_params = {
                "processId": os.getpid(),
                "rootPath": os.path.abspath(root_dir),
                "rootUri": self.root_uri,
                "capabilities": {
                    "textDocument": {
                        "completion": {
                            "completionItem": {
                                "snippetSupport": True
                            }
                        }
                    }
                },
                "workspaceFolders": [
                    {
                        "uri": self.root_uri,
                        "name": os.path.basename(root_dir)
                    }
                ]
            }
            
            self._initialize_id = self.send_request("initialize", initialize_params)
            log_to_file(f"LSP Server ({language}) started (PID: {self.process.pid}) for {root_dir}")
            return True
        except Exception as e:
            log_to_file(f"Failed to start LSP Server ({language}): {e}")
            return False

    def stop(self):
        if self.process:
            self.process.terminate()
            self.process = None
            self.current_language = None
            log_to_file("LSP Server stopped")

    def send_request(self, method, params):
        if not self.process or not self.process.stdin:
            return -1

        self._id_counter += 1
        request_id = self._id_counter
        request = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
            "params": params
        }
        self._send(request)
        return request_id

    def send_notification(self, method, params):
        if not self.process or not self.process.stdin:
            return

        notification = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params
        }
        self._send(notification)

    def _send(self, data):
        if not self.process or self.process.poll() is not None:
            return
        
        # If not ready, queue everything except initialize/initialized
        method = data.get("method")
        if not self.is_ready and method not in ["initialize", "initialized"]:
            log_to_file(f"LSP: Queueing {method} until server is ready.")
            self._message_queue.append(data)
            return

        body = json.dumps(data)
        content = f"Content-Length: {len(body)}\r\n\r\n{body}"
        try:
            self.process.stdin.write(content.encode("utf-8"))
            self.process.stdin.flush()
        except (BrokenPipeError, OSError) as e:
            log_to_file(f"LSP Critical Error (Broken Pipe): {e}. Server may have crashed.")
            self._handle_crash()

    def _flush_queue(self):
        """Send all queued messages after initialization."""
        if not self.is_ready or not self._message_queue:
            return
        
        log_to_file(f"LSP: Flushing {len(self._message_queue)} queued messages.")
        for data in self._message_queue:
            self._send(data)
        self._message_queue = []

    def _handle_crash(self):
        """Handle unexpected LSP server exit and try to restart."""
        if not self.current_language or not self._root_dir:
            return

        # Prevent infinite restart loops
        if self._restart_count < self._max_restarts:
            self._restart_count += 1
            log_to_file(f"LSP Attempting auto-restart ({self._restart_count}/{self._max_restarts}) for {self.current_language}...")
            if self.app:
                self.app.notify(f"LSP Server ({self.current_language}) crashed. Restarting...", severity="warning")
            
            # Use call_after_refresh or a small delay if needed, but start() is safe enough
            self.start(self._root_dir, self.current_language, is_restart=True)
        else:
            msg = f"LSP Server ({self.current_language}) keeps crashing. Disabling LSP for this session."
            log_to_file(msg)
            if self.app:
                self.app.notify(msg, severity="error", title="LSP Failure", timeout=10)
            self.stop()

    def _read_loop(self):
        # Capture current process to avoid issues if self.process changes
        proc = self.process
        if not proc:
            return

        # Thread to read stderr
        def read_stderr(p):
            while p and p.stderr:
                try:
                    line = p.stderr.readline().decode("utf-8")
                    if line:
                        log_to_file(f"LSP Server STDERR: {line.strip()}")
                    else:
                        break
                except:
                    break
        
        threading.Thread(target=read_stderr, args=(proc,), daemon=True).start()

        while proc and proc.stdout:
            try:
                line = proc.stdout.readline().decode("utf-8")
                if not line:
                    break
                if line.startswith("Content-Length:"):
                    length = int(line.split(":")[1].strip())
                    # Skip until \r\n\r\n
                    while True:
                        line = proc.stdout.readline().decode("utf-8")
                        if line == "\r\n" or line == "\n":
                            break
                    
                    # Robust reading of the body based on Content-Length
                    chunks = []
                    bytes_read = 0
                    while bytes_read < length:
                        chunk = proc.stdout.read(min(length - bytes_read, 4096))
                        if not chunk:
                            break
                        chunks.append(chunk)
                        bytes_read += len(chunk)
                    
                    body = b"".join(chunks).decode("utf-8")
                    response = json.loads(body)
                    
                    # Post response message back to app if available
                    if self.app and ("result" in response or "error" in response) and response.get("id") is not None:
                        self.app.post_message(self.Response(response))
                    
                    # LOG EVERYTHING for debugging (truncated for log safety if too long)
                    res_data = response.get("result")
                    if res_data:
                        items = []
                        if isinstance(res_data, list):
                            items = res_data
                        elif isinstance(res_data, dict):
                            items = res_data.get("items", [])
                        
                        if items:
                            filtered_items = [
                                item for item in items 
                                if not item.get("label", "").startswith("_")
                            ]
                            
                            log_to_file(f"LSP Response ID {response.get('id')}: Found {len(items)} items, filtered down to {len(filtered_items)} public items.")
                            sample = [i.get("label", "") for i in filtered_items[:15]]
                            log_to_file(f"LSP Top Suggestions: {', '.join(sample)}")
                            
                            # Keep filtered items for UI
                            if isinstance(res_data, dict):
                                response["result"]["items"] = filtered_items
                            else:
                                response["result"] = filtered_items

                    log_msg = json.dumps(response)
                    if len(log_msg) > 1000:
                        log_to_file(f"LSP Incoming (Truncated): {log_msg[:1000]}...")
                    else:
                        log_to_file(f"LSP Incoming: {log_msg}")
                    
                    # Handle specific logic
                    if "result" in response and response.get("id") is not None:
                        # If it's the initialize response, send 'initialized'
                        if response["id"] == self._initialize_id:
                            self.send_notification("initialized", {})
                            self.is_ready = True
                            log_to_file(f"LSP Initialized ({self.current_language})")
                            
                            # Notify App and flush queue
                            if self.app:
                                self.app.post_message(self.Ready(self.current_language))
                            
                            self._flush_queue()

                        # log_to_file(f"LSP Response ID {response['id']}: {json.dumps(response['result'], indent=2)}")
                    elif "error" in response:
                        log_to_file(f"LSP Error: {json.dumps(response['error'])}")
                    elif "method" in response:
                        # Notification from server
                        pass
            except Exception as e:
                log_to_file(f"LSP Read Error: {e}")
                break
        
        # If loop exits but we didn't call stop() manually, it's a crash
        if self.process == proc and proc.poll() is not None:
             log_to_file(f"LSP Server {self.current_language} exited with code {proc.poll()}")
             self._handle_crash()
