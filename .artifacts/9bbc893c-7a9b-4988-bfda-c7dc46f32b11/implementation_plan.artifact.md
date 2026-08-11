# Implementation Plan - Gemini Chat UI Toggle

Implement a Chat UI panel for Gemini that replaces the Directory Tree explorer when toggled with the F1 key.

## User Review Required

> [!NOTE]
> - The Chat UI will occupy the same space as the Directory Tree within the `#explorer_panel`.
> - Toggling F1 will alternate between the Directory Tree and the Gemini Chat panel.
> - If the `#explorer_panel` was hidden (via F3), pressing F1 will automatically show it.

## Proposed Changes

### [UI Components]

#### [NEW] [chat_panel.py](file:////wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/chat_panel.py)
- Create a `GeminiChatPanel` class (initially empty with a placeholder).

#### [MODIFY] [style.tcss](file:////wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/style.tcss)
- Add styling for `#chat_panel` to match the explorer's look (border, background, etc.).

### [Application Logic]

#### [MODIFY] [app.py](file:////wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/app.py)
- Import `GeminiChatPanel`.
- Update `compose` to yield `GeminiChatPanel` inside `#explorer_panel` (initially hidden).
- Update `action_ask_ai` (F1) to:
    - Toggle the `display` property between `#directory_tree` and `#chat_panel`.
    - Ensure `#explorer_panel.display` is `True`.
    - Handle focus switching.

## Verification Plan

### Manual Verification
- Press F1: Verify the Directory Tree is hidden and the Gemini Chat panel appears in its place.
- Press F1 again: Verify the Gemini Chat panel is hidden and the Directory Tree reappears.
- Press F3 to hide the explorer panel, then press F1: Verify the explorer panel reappears showing the Chat UI.
- Verify the layout remains consistent (e.g., width 50% split).
