# Implement Gemini Chat Panel Toggle (F1)

The goal is to implement a toggleable Chat panel on the right side of the editor, triggered by the `F1` key or the "Help" toolbar button. When active, the panel replaces the directory tree (hides it) and resizes the editor.

## Proposed Changes

### [retrocode](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode)

#### [MODIFY] [style.tcss](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/style.tcss)
- Add styles for `#chat_panel`:
    - `display: none` by default.
    - `width: 40%`.
    - `height: 1fr`.
    - `border: double $retro-grey`.
    - `background: $retro-blue` (to match the retro theme).
    - `color: $retro-white`.

#### [MODIFY] [app.py](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/app.py)
- **Update `compose`**:
    - Add a `Vertical` container with `id="chat_panel"` after the editor widget.
    - Set its `border_title` to `"Gemini"`.
- **Update `action_ask_ai`**:
    - Change it from a network-calling async function to a synchronous layout toggle function (it can stay async if needed, but the layout toggle itself is fast).
    - Logic:
        - Toggle `chat_panel.display`.
        - If showing:
            - `explorer_panel.display = False`.
            - `editor.styles.width = "60%"`.
            - `chat_panel.focus()`.
        - If hiding:
            - `editor.styles.width = "100%"` (or restore previous state).
            - `editor.focus()`.

## Verification Plan

### Manual Verification
1.  Run the application: `python src/retrocode/main.py`.
2.  Press `F1`.
    - Observe that the Directory Tree (left panel) disappears.
    - Observe that a new panel labeled "Gemini" appears on the right.
    - Observe that the editor is resized to roughly 60% of the screen.
3.  Press `F1` again.
    - Observe that the "Gemini" panel disappears.
    - Observe that the editor expands (and optionally, the Directory Tree remains hidden or reappears).
4.  Click the "Help (F1)" button on the toolbar and verify the same behavior.
