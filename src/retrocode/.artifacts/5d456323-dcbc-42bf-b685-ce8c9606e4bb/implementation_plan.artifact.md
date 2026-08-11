# Revert Hamburger Menu Changes

This plan reverts the changes made specifically to the `HamburgerMenu` in `menu.py` and `style.tcss` to restore stability, while keeping other dialog improvements intact.

## Proposed Changes

### [retrocode]

#### [MODIFY] [menu.py](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/menu.py)
- Revert `HamburgerMenu.compose` to yield `OptionList` directly without the `Vertical` wrapper or `border_title`.
- Remove the `on_mount` method that was added as a workaround.

#### [MODIFY] [style.tcss](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/style.tcss)
- Remove the `/* Hamburger Menu */` CSS section and all its rules.

## Verification Plan

### Manual Verification
- Press `F12` to open the menu. It should open in its original "full-screen list" style.
- Select an item (e.g., "Git" or "Switch Local/SSH"). It should no longer throw a `ScreenStackError`.
- Verify other dialogs (Git, SSH, Input) still have their new rounded borders and titles.
