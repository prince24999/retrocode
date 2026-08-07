# Implementation Plan - Basic Git Integration with HTTPS Credentials

Implement basic Git functionality (Status, Init, Clone, Pull, Push) using HTTPS authentication with Username and Token. Credentials will be persisted in a JSON file.

## User Review Required

> [!IMPORTANT]
> - Credentials (Username/Token) will be stored in a local JSON file: `~/.retrocode_git.json`.
> - Git commands will use the format `https://<username>:<token>@github.com/...` to avoid interactive prompts.
> - **Caution**: Token will be stored in plain text in the JSON file. Ensure the file has restricted permissions.
> - For `Pull` and `Push` on existing repositories, the app will attempt to update the remote URL to include the stored credentials if it's an HTTPS remote.

## Proposed Changes

### [Component Name] Git Credentials & Storage

#### [MODIFY] [config.py](file:///home/vp/Projects/retrocode/src/retrocode/config.py)
- Define `GIT_CREDS_PATH` (e.g., `os.path.expanduser("~/.retrocode_git.json")`).

#### [NEW] [git_utils.py](file:///home/vp/Projects/retrocode/src/retrocode/git_utils.py)
- `GitCredentialsManager`: Logic to read/write the JSON file.
- `inject_creds(url, username, token)`: Helper to transform HTTPS URLs to include credentials.

### [Component Name] Git UI & Logic

#### [NEW] [git_dialogs.py](file:///home/vp/Projects/retrocode/src/retrocode/git_dialogs.py)
- `GitCredentialsDialog`: Form to input Username and Token.
- `GitDialog`: Main menu for Status, Clone, Pull, Push, Init.

#### [MODIFY] [menu.py](file:///home/vp/Projects/retrocode/src/retrocode/menu.py)
- Add "Git" to the `HamburgerMenu`.

#### [MODIFY] [app.py](file:///home/vp/Projects/retrocode/src/retrocode/app.py)
- Handle "Git" menu selection.
- Implement logic to check for credentials before performing Git actions.
- Implement Git command execution logic:
    - **Clone**: Ask for URL, inject credentials, and run `git clone`.
    - **Pull/Push**: Detect remote URL, inject credentials if HTTPS, and run the command.
    - **Status/Init**: Run standard git commands.

## Verification Plan

### Manual Verification
1.  **Credential Setup**: Delete the JSON file if it exists. Open the Git menu. The `GitCredentialsDialog` should appear. Enter valid/dummy data and save.
2.  **Persistence**: Restart the app. Open the Git menu. It should skip the credentials input and show the `GitDialog` directly.
3.  **Clone**: Clone a repository. Verify it works without asking for a password in the terminal.
4.  **Pull/Push**: Test on a repository where you have access.
5.  **Environment**: Test both on Local and SSH (Note: SSH remote will still look for the JSON on the *local* machine where the TUI is running, or should it be on the remote? User said "lưu thành 1 file json", usually meaning where the app state lives).
    - *Clarification*: If connected via SSH, the app is running locally but commands run remotely. The JSON file will be on the **local** machine. The credentials will be sent as part of the command string to the remote.
