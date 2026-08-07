# Implementation Plan - LSP Menu Behavioral Improvements

Improve the LSP completion menu behavior to be more intuitive, specifically handling the `Backspace` key to hide or update the menu.

## Proposed Changes

### [Component Name] Editor Behavior

#### [MODIFY] [regextextarea.py](file:///home/vp/Projects/retrocode/src/retrocode/regextextarea.py)

Modify the `_on_key` method in `RegexTextArea` to:
1.  Immediately hide the completion menu when `Backspace` is pressed if the menu is currently visible.
2.  Include `Backspace` in the debounced LSP trigger logic so that suggestions stay relevant as the user deletes characters within a word.

```python
    def _on_key(self, event: Key) -> None:
        # ... existing navigation logic ...
        if menu.display:
            # ...
            elif event.key == "backspace":
                menu.display = False
                # Do NOT stop event here, let the deletion happen

        # ... existing trigger logic ...
        elif event.key == "backspace" or (len(event.key) == 1 and (event.key.isalnum() or event.key == "_")):
            self._lsp_timer = self.set_timer(0.3, self._trigger_lsp)
```

## Verification Plan

### Manual Verification
1.  Type a trigger character (e.g., `.`) to show the menu. Press `Backspace`. The menu should disappear.
2.  Type a word to show suggestions. Press `Backspace` to delete a character. The menu should hide immediately and then reappear after ~300ms with updated suggestions for the new prefix.
