"""Modal dialogs for RetroCode application."""
from textual.app import ComposeResult
from textual.containers import Container, Vertical, Horizontal
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    Input,
    ListView,
    ListItem,
    Static,
)

from retrocode.small_button import SmallButton


class SSHDialog(ModalScreen):
    """SSH connection dialog."""
    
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
        """Compose the SSH dialog."""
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
        )

    def on_small_button_pressed(self, event: SmallButton.Pressed) -> None:
        """Handle SmallButton press events."""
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

    # 1. Thêm Bindings để bắt phím ESC
    BINDINGS = [
        ("escape", "cancel_dialog", "Cancel")
    ]
    # 2. Định nghĩa action xử lý khi bấm ESC (trả về None tương tự nút Cancel)
    def action_cancel_dialog(self) -> None:
        """Đóng dialog khi nhấn ESC."""
        self.dismiss(None)

class FolderDialog(ModalScreen):
    """Folder selection dialog."""
    
    def __init__(self, folders: list[str]):
        """Initialize with folder list."""
        super().__init__()
        self.folders = folders

    def compose(self) -> ComposeResult:
        """Compose the folder selection dialog."""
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
        """Handle mount event."""
        if self.folders:
            self.query_one("#folder_list", ListView).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button press events."""
        if event.button.id == "select" and self.folders:
            selected = self.query_one("#folder_list", ListView).highlighted_child
            if selected:
                folder_name = selected.query_one(Static).renderable
                self.dismiss(folder_name)
        else:
            self.dismiss(None)

