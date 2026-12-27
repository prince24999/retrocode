# src/retrocode/git_dialogs.py
from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.screen import ModalScreen
from textual.widgets import Input, Static, OptionList
from retrocode.small_button import SmallButton

class GitCredentialsDialog(ModalScreen):
    """Dialog to input Git HTTPS credentials."""

    def compose(self) -> ComposeResult:
        with Vertical() as v:
            v.border_title = "Git HTTPS Credentials"
            yield Static("Username:")
            yield Input(placeholder="Github User", id="username")
            yield Static("Token / Password:")
            yield Input(placeholder="Personal Access Token", password=True, id="token")
            with Horizontal(classes="dialog-buttons"):
                yield SmallButton("Save", id="save", variant="primary")
                yield SmallButton("Cancel", id="cancel")

    def on_small_button_pressed(self, event: SmallButton.Pressed) -> None:
        if event.button.id == "save":
            username = self.query_one("#username", Input).value
            token = self.query_one("#token", Input).value
            if username and token:
                self.dismiss({"username": username, "token": token})
            else:
                self.app.notify("Please enter both username and token", severity="warning")
        else:
            self.dismiss(None)

    BINDINGS = [("escape", "dismiss_dialog", "Close")]

    def action_dismiss_dialog(self) -> None:
        """Close dialog when ESC is pressed."""
        self.dismiss(None)

class GitDialog(ModalScreen):
    """Main Git menu dialog."""

    def compose(self) -> ComposeResult:
        with Vertical() as v:
            v.border_title = "Git Menu"
            yield OptionList(
                "Status",
                "Init",
                "Clone",
                "Add & Commit",
                "Add, Commit & Push",
                "Push (Only)",
                "Set Remote",
                "Pull",
                "Update Credentials",
                id="git_options"
            )
            yield SmallButton("Close", id="close")

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(event.option.prompt)

    def on_small_button_pressed(self, event: SmallButton.Pressed) -> None:
        self.dismiss(None)

    BINDINGS = [("escape", "dismiss_dialog", "Close")]

    def action_dismiss_dialog(self) -> None:
        """Close dialog when ESC is pressed."""
        self.dismiss(None)
