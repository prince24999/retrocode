# Implementation Plan: Chat Input Refinements

Improve the Gemini Chat user experience by automating focus and adding keyboard shortcuts for sending messages.

## User Review Required

> [!TIP]
> **Enter vs. Shift+Enter**: As requested, pressing **Enter** will now send the message immediately. If you need to type a multi-line message, use **Shift+Enter** to add a new line. This matches the standard behavior of most chat applications.

## Proposed Changes

### [retrocode](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode)

#### [MODIFY] [app.py](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/app.py)
- **Automatic Focus**:
    - Update the `do_stream_call` inner function in `handle_chat_send`.
    - After the API response stream is fully consumed (at the end of the `with` block), add `self.call_from_thread(self.query_one("#chat_input").focus)`.
- **Keyboard Shortcuts**:
    - Create a small custom class `ChatInput(TextArea)` that overrides `on_key`.
    - Logic for `on_key(event)`:
        - If `event.key == "enter"` and no modifiers (or just Enter):
            - Call `self.app.run_worker(self.app.handle_chat_send())`.
            - `event.prevent_default()` and `event.stop()`.
        - If `event.key == "shift+enter"`:
            - Let the default `TextArea` behavior handle the newline.
    - Update `RetroCode.compose` to use `ChatInput` instead of `TextArea` for `#chat_input`.

#### [MODIFY] [style.tcss](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/style.tcss)
- Update selector `#chat_input` to apply to the new `ChatInput` class if necessary (though using the ID should remain valid).

## Verification Plan

### Manual Verification
1.  Open Gemini Chat (`F1`).
2.  Type a message and press **Enter**.
    - Verify the message is sent and "Thinking..." appears.
3.  While Gemini is responding, wait for it to finish.
    - Verify the focus automatically returns to the input box.
4.  Type a message, press **Shift+Enter**, then type more.
    - Verify a new line is created without sending the message.
5.  Press **Enter** to send the multi-line message.
    - Verify it sends correctly.
