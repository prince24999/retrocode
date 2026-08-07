# src/retrocode/menu.py
from textual.screen import ModalScreen
from textual.widgets import OptionList, Input, Static
from textual.containers import Vertical, Horizontal
from textual.app import ComposeResult
from textual.events import Click
from retrocode.small_button import SmallButton
import asyncio


class InputDialog(ModalScreen):
    """Input dialog for creating new files/folders using SmallButton."""

    CSS = """
    InputDialog {
        align: center middle;
    }

    InputDialog > Vertical {
        width: 50;
        height: 11;
        border: solid green;
        background: $surface;
        padding: 1 2;
    }

    #dialog_title {
        text-align: center;
        text-style: bold;
        margin-bottom: 1;
    }

    #name_input {
        margin-bottom: 1;
    }

    #ok_btn {
        width: 50%;
        height: auto;
        margin: 0;
    }
    #cancel_btn {
        width: 50%;
        height: auto;
        margin-left: 1;
    }

    """

    def __init__(self, title: str = "Enter Name"):
        super().__init__()
        self.title = title

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(self.title, id="dialog_title")
            yield Input(placeholder="Enter name...", id="name_input")
            yield Horizontal(
                SmallButton("OK", variant="primary", id="ok_btn"),
                SmallButton("Cancel", variant="default", id="cancel_btn"),
            )

    # 1. Bindings to catch ESC key
    BINDINGS = [
        ("escape", "cancel_dialog", "Cancel")
    ]
    # 2. Action handler for ESC (returns None, same as Cancel button)
    def action_cancel_dialog(self) -> None:
        """Close dialog when ESC is pressed."""
        self.dismiss(None)

    def on_key(self, event) -> None:
        """Block App shortcuts from bubbling up, but allow Dialog keys and input to function."""
        
        # 1. If key is in Dialog BINDINGS (like escape) -> Allow it
        if event.key in self._bindings.key_to_bindings:
            return
            
        # 2. List of system/functional keys that MUST be passed to Input for processing
        allowed_keys = {
            "enter", "return",          # Enter key to submit form
            "backspace", "delete",      # Deletion keys
            "left", "right",            # Cursor navigation keys in input field
            "home", "end",              # Start/end of line keys
            "tab", "shift+tab"          # Focus switching keys between Input and Button
        }
        if event.key in allowed_keys:
            return
            
        # 3. If it's a normal character key (Textual notation "char:a", "char:1"...) -> Allow for typing
        if event.key.startswith("char:"):
            return

        # Others (F1 -> F12, Ctrl+..., Alt+... from parent App level) -> Block here!
        event.stop()
        event.prevent_default()

    def on_mount(self) -> None:
        """Focus input when dialog appears so Enter sends Input.Submitted."""
        try:
            self.query_one("#name_input", Input).focus()
        except Exception:
            pass

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """When Enter is pressed in Input: trigger OK button behavior (via button pipeline)."""
        try:
            ok_btn = self.query_one("#ok_btn", SmallButton)
            # Call press() to trigger button handling flow
            ok_btn.press()
        except Exception:
            # Fallback: if button not found, dismiss directly
            val = self.query_one("#name_input", Input).value
            self.dismiss(val)

    # Handle events from SmallButton
    def on_small_button_pressed(self, event: SmallButton.Pressed) -> None:
        button_id = event.button.id
        if button_id == "ok_btn":
            val = self.query_one("#name_input", Input).value
            self.dismiss(val)
        elif button_id == "cancel_btn":
            self.dismiss(None)


class HamburgerMenu(ModalScreen):
    """Main menu."""

    def compose(self):
        yield OptionList(
            "Refresh Folder",
            "Set root folder",
            "Git",
            "Switch Local/SSH",
            "New Folder",
            "New File",
            "Quit",
            id="main_menu",
        )

    # 1. Specific bindings for Menu to catch F12 and ESC
    BINDINGS = [
        ("f12", "close_menu", "Close"),
        ("escape", "close_menu", "Close"),
    ]

    # 2. Action handler to close menu on shortcut press
    def action_close_menu(self) -> None:
        """Close menu when F12 or ESC is pressed."""
        self.dismiss(None)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        option = event.option.prompt

        if option == "Quit":
            self.app.exit()
        elif option in ["Refresh Folder", "Set root folder", "Git", "New Folder", "New File", "Switch Local/SSH"]:
            # Return selected action to the caller (App) and close menu
            self.dismiss(option)

    def on_click(self, event: Click) -> None:
        """Close menu when clicking outside the menu area."""
        option_list = self.query_one("#main_menu", OptionList)
        if not option_list.region.contains(event.x, event.y):
            self.dismiss()

    def on_key(self, event) -> None:
        """Allow Dialog keys and system navigation keys, block others from bubbling to App."""
        
        # System navigation keys that must be passed to child Widget
        allowed_keys = {
            "up", "down", "enter"
        }
        
        # 1. If key is in Dialog BINDINGS (ESC, F12...) -> Allow
        if event.key in self._bindings.key_to_bindings:
            return
            
        # 2. If it's a system navigation key from above -> Allow
        if event.key in allowed_keys:
            return
            
        # 3. If user is typing normal characters/numbers (Textual notation "char:...") -> Allow
        if event.key.startswith("char:"):
            return

        # Others (F1->F10, Ctrl+..., Alt+... from App level) -> Block here!
        event.stop()
        event.prevent_default()
