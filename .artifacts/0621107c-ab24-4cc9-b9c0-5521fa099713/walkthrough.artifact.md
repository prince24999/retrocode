# Walkthrough - Basic Git Integration with HTTPS Credentials

I have implemented basic Git functionality in RetroCode, allowing you to manage repositories using HTTPS authentication (Username/Token).

## Changes Made

### Configuration and Utilities

- **`config.py`**: Added `GIT_CREDS_PATH` pointing to `~/.retrocode_git.json`.
- **`git_utils.py`**: Added a credential manager to save/load JSON credentials and a URL injector to embed credentials into HTTPS Git URLs.

### User Interface

- **`git_dialogs.py`**:
    - Created `GitCredentialsDialog` for entering Username and Personal Access Token.
    - Created `GitDialog` as the main menu for Git operations (Status, Init, Clone, Pull, Push).
- **`menu.py`**: Added a "Git" entry to the main Hamburger Menu (F12).

### Application Logic

- **`app.py`**:
    - Integrated the Git workflow: when "Git" is selected, the app checks for existing credentials. If missing, it prompts the user to enter them.
    - Implemented `Status`, `Init`, `Clone`, `Pull`, and `Push` commands using `CommandFactory`.
    - `Clone` specifically prompts for a URL and automatically injects the stored credentials to ensure a seamless HTTPS clone.

## How to Use

1.  Press **F12** to open the menu.
2.  Select **Git**.
3.  If it's your first time, enter your **GitHub Username** and **Personal Access Token**. These will be saved to `~/.retrocode_git.json`.
4.  Choose a Git action:
    - **Status**: View modified files in the current directory.
    - **Init**: Initialize a new Git repository.
    - **Clone**: Enter a repository URL to clone it into the current directory.
    - **Pull / Push**: Update or upload changes to the remote repository.

> [!IMPORTANT]
> The app uses the format `https://username:token@github.com/...` for authentication. Make sure your Token has the necessary scopes (repo, workflow, etc.) for the operations you intend to perform.

> [!TIP]
> You can update your credentials at any time by selecting **Update Credentials** from the Git menu.
