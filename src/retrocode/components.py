"""UI components for RetroCode application."""
from textual.widgets import Header, Static


class ClickableLabel(Static):
    """Clickable label for folder navigation."""
    
    def on_click(self, event):
        """Handle click event to navigate to parent folder."""
        self.app.notify("Up One Level Folder clicked!", title="RetroCode")
        
        if self.app.current_path and self.app.current_path != "/":
            # Determine path module based on connection type
            if self.app.remote_connected:
                import posixpath as path_mod
            else:
                import os.path as path_mod

            parent_path = path_mod.dirname(self.app.current_path)
            if not parent_path or parent_path == "":
                parent_path = "/"
                
            self.app.run_worker(lambda: self.app.populate_explorer(parent_path))
            self.app.current_path = parent_path


class RetroHeader(Header):
    """Custom header for RetroCode application."""
    
    def format_title(self) -> str:
        """Format and return the header title."""
        return super().format_title()
