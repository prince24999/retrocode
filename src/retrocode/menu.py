# src/retrocode/menu.py
from textual.screen import ModalScreen
from textual.widgets import OptionList, Input, Button, Static
from textual.containers import Vertical, Horizontal
from textual.app import ComposeResult
from textual.events import Click, Key


class InputDialog(ModalScreen):
    """Input dialog for creating new files/folders."""
    
    CSS = """
    InputDialog {
        align: center middle;
    }
    
    InputDialog > Vertical {
        width: 50;
        height: auto;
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
    
    .dialog_buttons {
        height: auto;
        margin-top: 1;
    }
    """
    
    def __init__(self, title: str = "Enter Name"):
        """Initialize the input dialog."""
        super().__init__()
        self.title = title
        self.result = None
    
    def compose(self) -> ComposeResult:
        """Compose the dialog."""
        with Vertical():
            yield Static(self.title, id="dialog_title")
            yield Input(placeholder="Enter name...", id="name_input")
            with Horizontal(classes="dialog_buttons"):
                yield Button("OK", id="ok_btn", variant="primary")
                yield Button("Cancel", id="cancel_btn")
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button presses."""
        if event.button.id == "ok_btn":
            input_widget = self.query_one("#name_input", Input)
            self.result = input_widget.value
            self.dismiss(self.result)
        elif event.button.id == "cancel_btn":
            self.dismiss(None)
    
    def on_key(self, event: Key) -> None:
        """Handle key presses."""
        if event.key == "enter":
            input_widget = self.query_one("#name_input", Input)
            self.result = input_widget.value
            self.dismiss(self.result)
        elif event.key == "escape":
            self.dismiss(None)


class HamburgerMenu(ModalScreen):
    """Hamburger menu modal screen."""
    
    CSS = """
    HamburgerMenu {
        align: left top;
    }
    
    OptionList {
        width: 40;
        height: auto;
        margin-left: 1;
        margin-top: 1;
    }
    """
    
    def compose(self):
        """Compose the menu."""
        yield OptionList(
            "Switch Local/SSH",
            "New Folder",
            "New File",
            "Quit",
            id="main_menu"
        )

    async def _handle_new_item(self, item_type: str) -> None:
        """Handle creating new file or folder."""
        title = f"Create New {item_type.title()}"
        result = await self.app.push_screen_wait(InputDialog(title))
        
        if result:
            self.app.notify(f"Created {item_type}: {result}", title="RetroCode")
        
        self.dismiss()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        """Handle option selection."""
        option = event.option.prompt
        
        if option == "Quit":
            self.app.exit()
        elif option == "New Folder":
            self.app.run_worker(self._handle_new_item("folder"))
        elif option == "New File":
            self.app.run_worker(self._handle_new_item("file"))
        elif option == "Switch Local/SSH":
            self.app.notify("Switching Local/SSH...", title="RetroCode")
            self.dismiss()
    
    def on_click(self, event: Click) -> None:
        """Close menu when clicking outside of it."""
        # Get the OptionList widget
        try:
            option_list = self.query_one("#main_menu", OptionList)
            # Check if click is outside the OptionList region
            if not option_list.region.contains((event.x, event.y)):
                self.dismiss()
        except:
            # If we can't find the widget, just close
            self.dismiss()
    
    def on_key(self, event: Key) -> None:
        """Close menu on ESC key."""
        if event.key == "escape":
            self.dismiss()

