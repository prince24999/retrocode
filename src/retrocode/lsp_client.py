import subprocess
import json
import threading
import sys
import os
from retrocode.utils import log_to_file

class LSPClient:
    def __init__(self):
        self.process = None
        self.reader_thread = None
        self._id_counter = 0
        self.root_uri = ""

    def start(self, root_dir: str):
        if self.process:
            self.stop()

        self.root_uri = f"file://{os.path.abspath(root_dir)}"
        
        # Try to find pyright or pylsp
        import shutil
        if shutil.which("pyright"):
            cmd = ["pyright", "--langserver"]
        elif shutil.which("pylsp"):
            cmd = ["pylsp"]
        else:
            log_to_file("LSP Error: Neither 'pyright' nor 'pylsp' found in PATH.")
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
            self.send_request("initialize", {
                "processId": os.getpid(),
                "rootUri": self.root_uri,
                "capabilities": {}
            })
            log_to_file(f"LSP Server started (PID: {self.process.pid}) for {root_dir}")
            return True
        except Exception as e:
            log_to_file(f"Failed to start LSP Server: {e}")
            return False

    def stop(self):
        if self.process:
            self.process.terminate()
            self.process = None
            log_to_file("LSP Server stopped")

    def send_request(self, method, params):
        if not self.process or not self.process.stdin:
            return

        self._id_counter += 1
        request = {
            "jsonrpc": "2.0",
            "id": self._id_counter,
            "method": method,
            "params": params
        }
        self._send(request)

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
        body = json.dumps(data)
        content = f"Content-Length: {len(body)}\r\n\r\n{body}"
        try:
            self.process.stdin.write(content.encode("utf-8"))
            self.process.stdin.flush()
        except Exception as e:
            log_to_file(f"LSP Send Error: {e}")

    def _read_loop(self):
        while self.process and self.process.stdout:
            try:
                line = self.process.stdout.readline().decode("utf-8")
                if not line:
                    break
                if line.startswith("Content-Length:"):
                    length = int(line.split(":")[1].strip())
                    # Skip until \r\n\r\n
                    while True:
                        line = self.process.stdout.readline().decode("utf-8")
                        if line == "\r\n" or line == "\n":
                            break
                    
                    body = self.process.stdout.read(length).decode("utf-8")
                    response = json.loads(body)
                    
                    # Log important results
                    if "result" in response and response.get("id") is not None:
                        # If it's the initialize response, send 'initialized'
                        if response["id"] == 1: # Our first request was initialize
                            self.send_notification("initialized", {})
                            log_to_file("LSP Initialized")

                        log_to_file(f"LSP Response ID {response['id']}: {json.dumps(response['result'], indent=2)}")
                    elif "error" in response:
                        log_to_file(f"LSP Error: {json.dumps(response['error'])}")
                    elif "method" in response:
                        # Notification from server
                        pass
            except Exception as e:
                log_to_file(f"LSP Read Error: {e}")
                break
