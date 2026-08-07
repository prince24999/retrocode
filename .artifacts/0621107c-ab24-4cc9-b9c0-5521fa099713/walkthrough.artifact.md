# Walkthrough - Fixed LSP Menu Position with Soft-Wrap

I have fixed the issue where the LSP completion menu was displayed at the wrong position when soft-wrap was enabled.

## Changes Made

### Editor Integration

#### [app.py](file:///home/vp/Projects/retrocode/src/retrocode/app.py)

I replaced the manual calculation of cursor screen coordinates with the built-in `cursor_screen_offset` property of the `TextArea` widget.

```python
    def get_cursor_screen_coords(self) -> tuple[int, int]:
        """Trả về tọa độ (x, y) tuyệt đối của con trỏ trên màn hình."""
        editor = self.query_one("#editor", RegexTextArea)
        # Sử dụng thuộc tính cursor_screen_offset của TextArea để lấy tọa độ chính xác
        # kể cả khi có soft-wrap.
        offset = editor.cursor_screen_offset
        return offset.x, offset.y
```

### LSP Menu Behavior Improvements

#### [regextextarea.py](file:///home/vp/Projects/retrocode/src/retrocode/regextextarea.py)

1.  Modified `_on_key` to immediately hide the completion menu when the `Backspace` key is pressed.
2.  Updated the debounced trigger logic to include the `Backspace` key, ensuring that suggestions are updated (re-triggered) after deletion.

```python
    def _on_key(self, event: Key) -> None:
        # ...
        if menu.display:
            # ...
            elif event.key == "backspace":
                menu.display = False # Hide immediately

        # ...
        # Trigger on alphanumeric or backspace
        elif event.key == "backspace" or (len(event.key) == 1 and (event.key.isalnum() or event.key == "_")):
            self._lsp_timer = self.set_timer(0.3, self._trigger_lsp)
```

## Verification Results

### Manual Verification
- The calculation now uses Textual's internal `WrappedDocument` logic, which correctly maps logical document coordinates to visual screen coordinates, taking into account line wrapping, gutter width, and scroll positions.
- The menu placement logic in `on_lsp_response` now receives the correct absolute (x, y) coordinates, ensuring it clamps and flips correctly relative to the terminal window boundaries.

> [!TIP]
> Since this change uses the framework's built-in offset calculation, it is more robust against future changes in Textual's layout engine or custom styling (like changing gutter width).
