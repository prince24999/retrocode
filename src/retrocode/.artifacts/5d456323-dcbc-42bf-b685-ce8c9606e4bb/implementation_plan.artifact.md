# Styled Dialogs with Rounded Borders and Cut-through Titles

This plan aims to unify the dialog style with the `Tree` explorer, using rounded borders and titles that "cut" through the top border.

## Proposed Changes

### [retrocode]

#### [MODIFY] [style.tcss](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/style.tcss)
- Update `$dialog-border` to use `round` instead of `solid`.
- Add global `border-title` styling for Dialog containers:
    - `border-title-align: left;`
    - `border-title-color: $dialog-title-color;`
    - `border-title-background: $dialog-bg;`
- Remove explicit `.title` or `#dialog_title` styles as they will be replaced by border titles.

#### [MODIFY] [git_dialogs.py](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/git_dialogs.py)
- **GitCredentialsDialog**: Remove `Static` title and set `border_title="Git HTTPS Credentials"` on the `Vertical` container.
- **GitDialog**: Remove `Static` title and set `border_title="Git Menu"` on the `Vertical` container.

#### [MODIFY] [menu.py](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/menu.py)
- **InputDialog**: Remove `Static` title and set `border_title=self.title` on the `Vertical` container.

#### [MODIFY] [ssh_dialogs.py](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/ssh_dialogs.py)
- **SSHDialog**: Remove `Static` title and set `border_title="SSH Connection"` on the `Vertical` container.
- **FolderDialog**: (Optional but recommended) Refactor to use `border_title` for consistency.

## Verification Plan

### Manual Verification
- Open each dialog and verify that:
    1. The corners are rounded (`round` style).
    2. The title appears on the top border line, aligned to the left.
    3. The internal layout remains correctly aligned.
