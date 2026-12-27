# src/retrocode/ssh_dialogs.py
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

    def compose(self) -> ComposeResult:
        """Compose the SSH dialog."""
        with Vertical() as v:
            v.border_title = "SSH Connection"
            yield SmallButton("Disconnect Current", id="disconnect")
            yield Input(placeholder="Host", value="", id="host")
            
            with Horizontal(classes="row"):
                yield Input(placeholder="User", value="", id="user", classes="half")
                yield Input(placeholder="Password", password=True, value="", id="password", classes="half")

            with Horizontal(classes="dialog-buttons"):
                yield SmallButton("Connect", id="connect")
                yield SmallButton("Cancel", id="cancel")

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

    # 1. Bindings to catch ESC key
    BINDINGS = [
        ("escape", "cancel_dialog", "Cancel")
    ]
    # 2. Action handler for ESC (returns None, same as Cancel button)
    def action_cancel_dialog(self) -> None:
        """Close dialog when ESC is pressed."""
        self.dismiss(None)

class FolderDialog(ModalScreen):
    """Folder selection dialog."""
    
    def __init__(self, folders: list[str]):
        """Initialize with folder list."""
        super().__init__()
        self.folders = folders

    def compose(self) -> ComposeResult:
        """Compose the folder selection dialog."""
        with Vertical() as v:
            v.border_title = "Select Project Folder"
            yield Static(
                f"SSH Status: {'Connected' if getattr(self.app, 'remote_connected', False) else 'Disconnected'}",
                classes="ssh_status",
            )
            with Container(classes="list_container"):
                if self.folders:
                    yield ListView(*[ListItem(Static(f)) for f in self.folders], id="folder_list")
                else:
                    yield Static("No project folders found in the current directory.")
            
            with Horizontal():
                yield Button("Select Folder", id="select", disabled=not self.folders)
                yield Button("Cancel", id="cancel")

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

    BINDINGS = [("escape", "dismiss_dialog", "Close")]

    def action_dismiss_dialog(self) -> None:
        """Close dialog when ESC is pressed."""
        self.dismiss(None)
