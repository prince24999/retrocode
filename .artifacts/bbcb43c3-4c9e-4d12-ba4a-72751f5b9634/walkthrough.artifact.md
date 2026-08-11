# Gemini Chat Panel Toggle Implementation

I have implemented the Gemini Chat panel and the layout toggle logic triggered by `F1`.

## Changes Made

### UI and Layout
- **[app.py](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/app.py)**:
    - Added a `#chat_panel` container to the main `compose` method.
    - Updated `action_ask_ai` (bound to `F1`) to toggle the visibility of the chat panel.
    - Implemented layout logic: when the chat panel is shown, the Directory Tree is hidden, and the editor is resized to 60% of the screen width.
- **[style.tcss](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/style.tcss)**:
    - Defined styles for `#chat_panel`: 40% width, double border, and retro blue background.
    - Adjusted default widths for explorer (30%) and editor (70%) to accommodate the new side-panel architecture.

## How to Use
1.  **Press F1** (or click "Help" on the toolbar):
    - The Directory Tree will disappear.
    - The Gemini Chat panel will appear on the right.
    - The Editor will shrink to 60% width.
2.  **Press F1 again**:
    - The Gemini Chat panel will disappear.
    - The Editor will expand back to its previous size (filling the space or sharing with the explorer if visible).

> [!NOTE]
> The content of the Chat panel is currently a placeholder as requested.
