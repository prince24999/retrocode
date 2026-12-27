# src/retrocode/ai_dialogs.py
import json
import os
import urllib.request
from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.screen import ModalScreen
from textual.widgets import Input, OptionList, Static
from retrocode.small_button import SmallButton

class AIConfigDialog(ModalScreen):
    """AI Configuration dialog for Gemini."""

    def __init__(self):
        super().__init__()
        self.config_path = os.path.join(os.path.dirname(__file__), "ai_config.json")
        self.config = self._load_config()

    def _load_config(self):
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"api_key": "", "model": "gemini-1.5-flash"}

    def compose(self) -> ComposeResult:
        with Vertical() as v:
            v.border_title = "AI Configuration"
            yield Static("Gemini API Key:")
            yield Input(
                placeholder="Enter API Key",
                value=self.config.get("api_key", ""),
                id="api_key_input",
                password=True
            )
            
            with Horizontal(classes="dialog-buttons"):
                yield SmallButton("Fetch Models", id="fetch_btn")
            
            yield Static("Select Model:")
            yield OptionList(id="model_list")
            
            with Horizontal(classes="dialog-buttons"):
                yield SmallButton("Save", variant="primary", id="save_btn")
                yield SmallButton("Cancel", variant="default", id="cancel_btn")

    def on_mount(self) -> None:
        model_list = self.query_one("#model_list", OptionList)
        saved_model = self.config.get("model", "")
        if saved_model:
            model_list.add_option(saved_model)
            model_list.highlighted = 0
        
        # Focus API Key input by default
        self.query_one("#api_key_input").focus()

    async def on_small_button_pressed(self, event: SmallButton.Pressed) -> None:
        button_id = event.button.id
        
        if button_id == "fetch_btn":
            await self.fetch_models()
        elif button_id == "save_btn":
            self.save_config()
        elif button_id == "cancel_btn":
            self.dismiss(None)

    async def fetch_models(self):
        api_key = self.query_one("#api_key_input", Input).value
        if not api_key:
            self.app.notify("API Key is required to fetch models!", severity="error")
            return

        self.app.notify("Fetching models...", title="Gemini AI")
        
        def do_fetch():
            url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
            try:
                req = urllib.request.Request(url)
                with urllib.request.urlopen(req) as response:
                    data = json.loads(response.read().decode())
                    models = [m["name"].split("/")[-1] for m in data.get("models", []) 
                             if "generateContent" in m.get("supportedGenerationMethods", [])]
                    return sorted(models)
            except Exception as e:
                return str(e)

        result = await self.run_worker(do_fetch, thread=True).wait()
        
        if isinstance(result, list):
            model_list = self.query_one("#model_list", OptionList)
            model_list.clear_options()
            for model in result:
                model_list.add_option(model)
            
            # Re-highlight saved model if it's in the list
            saved_model = self.config.get("model", "")
            for i, model in enumerate(result):
                if model == saved_model:
                    model_list.highlighted = i
                    break
            
            self.app.notify(f"Fetched {len(result)} models", title="Gemini AI")
        else:
            self.app.notify(f"Error: {result}", severity="error", title="Gemini AI")

    def save_config(self):
        api_key = self.query_one("#api_key_input", Input).value
        model_list = self.query_one("#model_list", OptionList)
        
        selected_index = model_list.highlighted
        model = ""
        if selected_index is not None:
            model = str(model_list.get_option_at_index(selected_index).prompt)

        new_config = {
            "api_key": api_key,
            "model": model
        }

        try:
            with open(self.config_path, "w") as f:
                json.dump(new_config, f, indent=4)
            self.app.notify("AI Configuration saved!", title="Gemini AI")
            self.dismiss(new_config)
        except Exception as e:
            self.app.notify(f"Failed to save config: {e}", severity="error")

    BINDINGS = [("escape", "dismiss_dialog", "Close")]
    def action_dismiss_dialog(self) -> None:
        self.dismiss(None)

    def on_key(self, event) -> None:
        """Allow Dialog keys and system navigation keys, block others from bubbling to App."""
        allowed_keys = {
            "up", "down", "enter", "tab", "shift+tab", "backspace", "delete", "left", "right", "home", "end"
        }
        if event.key in self._bindings.key_to_bindings or event.key in allowed_keys or event.key.startswith("char:"):
            return
        event.stop()
        event.prevent_default()
