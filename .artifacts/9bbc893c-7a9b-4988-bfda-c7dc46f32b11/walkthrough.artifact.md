# Walkthrough - Gemini AI Integration

I have implemented the Gemini AI integration in RetroCode. You can now configure your AI settings and use the F1 key to get assistance from Gemini.

## Changes

### 1. Main Menu Integration
- Added **AI Config** to the main menu (F12).
- Selecting this option opens the new AI Configuration dialog.

### 2. AI Configuration Dialog
- **API Key**: Secure input field for your Gemini API Key.
- **Fetch Models**: A button to automatically retrieve a list of available Gemini models (e.g., `gemini-1.5-flash`, `gemini-1.5-pro`).
- **Model Selection**: An `OptionList` to choose which model you want to use.
- **Persistence**: Settings are saved to `src/retrocode/ai_config.json` (within the app directory).

### 3. F1: Help (AI) Feature
- Binded to the **F1** key.
- If text is selected in the editor, it sends only the selection to Gemini.
- If no text is selected, it sends the entire editor content.
- The AI's response is inserted into the editor with a `/* AI Response */` header.

## How to use
1. Press **F12** to open the menu and select **AI Config**.
2. Enter your Gemini API Key and click **Fetch Models**.
3. Select a model from the list and click **Save**.
4. In the editor, type your question or select some code, then press **F1**.
5. Wait for the notification "Thinking..." and then the AI response will appear in your editor.

> [!NOTE]
> The implementation uses Python's standard `urllib.request` to avoid adding external dependencies like `requests` or `google-generativeai`.
