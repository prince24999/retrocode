# Implementation Plan - Gemini AI Configuration & Integration

Add Gemini AI support to RetroCode by implementing an AI Configuration dialog and binding the F1 key to call the Gemini API.

## User Review Required

> [!IMPORTANT]
> - I will use `urllib.request` from the Python standard library to interact with the Gemini API to avoid adding new dependencies like `google-generativeai` or `requests`.
> - The AI configuration will be stored in `src/retrocode/ai_config.json`.

## Proposed Changes

### [Core]

#### [NEW] [ai_dialogs.py](file:////wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/ai_dialogs.py)
- Implement `AIConfigDialog` with:
    - API Key input.
    - "Fetch Models" button to retrieve available Gemini models.
    - `OptionList` to display and select models.
    - Save/Cancel buttons.
    - Logic to load from and save to `ai_config.json`.

#### [MODIFY] [menu.py](file:////wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/menu.py)
- Add "AI Config" option to the `HamburgerMenu`'s `OptionList`.

#### [MODIFY] [app.py](file:////wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/app.py)
- Update `action_toggle_menu` to handle the "AI Config" selection and open `AIConfigDialog`.
- Implement `action_ask_ai` (F1) to:
    - Load the Gemini configuration.
    - If configured, send the current editor's content (or selection) to Gemini.
    - Display the AI response (perhaps in a notification or a new temporary file/buffer).

## Verification Plan

### Manual Verification
- Open the Main Menu (F12) and select "AI Config".
- Enter a Gemini API Key.
- Click "Fetch Models" and verify the list is populated.
- Select a model and click "Save".
- Verify `src/retrocode/ai_config.json` is created with the correct data.
- Re-open "AI Config" and verify data is pre-filled.
- Press F1 in the editor and verify Gemini is called (using the saved config).
