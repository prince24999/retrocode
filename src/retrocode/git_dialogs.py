from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.screen import ModalScreen
from textual.widgets import Input, Static, OptionList
from retrocode.small_button import SmallButton

class GitCredentialsDialog(ModalScreen):
    """Dialog to input Git HTTPS credentials."""

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static("Git HTTPS Credentials", classes="title"),
            Static("Username:"),
            Input(placeholder="e.g. github_user", id="username"),
            Static("Token / Password:"),
            Input(placeholder="Personal Access Token", password=True, id="token"),
            Horizontal(
                SmallButton("Save", id="save", variant="primary"),
                SmallButton("Cancel", id="cancel"),
            )
        )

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

class GitDialog(ModalScreen):
    """Main Git menu dialog."""

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static("Git Menu", classes="title"),
            OptionList(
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
            ),
            SmallButton("Close", id="close")
        )

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(event.option.prompt)

    def on_small_button_pressed(self, event: SmallButton.Pressed) -> None:
        self.dismiss(None)
