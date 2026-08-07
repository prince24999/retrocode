# Implementation Plan - Fix LSP Menu Position with Soft-Wrap

The goal is to fix the incorrect positioning of the LSP completion menu when soft-wrap is enabled in the editor.

## Proposed Changes

### [Component Name] Editor Integration

#### [MODIFY] [app.py](file:///home/vp/Projects/retrocode/src/retrocode/app.py)

Update the `get_cursor_screen_coords` method to use the built-in `cursor_screen_offset` property of the `TextArea` widget. This property correctly accounts for visual line wrapping, gutter width, scroll offsets, and absolute screen positioning.

```python
    def get_cursor_screen_coords(self) -> tuple[int, int]:
        """Trả về tọa độ (x, y) tuyệt đối của con trỏ trên màn hình."""
        editor = self.query_one("#editor", RegexTextArea)
        # Sử dụng thuộc tính cursor_screen_offset của TextArea để lấy tọa độ chính xác
        # kể cả khi có soft-wrap.
        offset = editor.cursor_screen_offset
        return offset.x, offset.y
```

## Verification Plan

### Automated Tests
- I'll create a small test script to verify that `cursor_screen_offset` returns different (and correct) values when soft-wrap is enabled vs disabled for a wrapped line.

### Manual Verification
- The user should verify that the completion menu now appears exactly at the cursor position even when the cursor is on a wrapped part of a long line.
- Check menu placement at the bottom and right edges of the screen to ensure the "flip" and "clamping" logic still works correctly with the new coordinates.
