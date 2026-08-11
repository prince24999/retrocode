# Walkthrough - Hamburger Menu Revert

I have reverted the changes to the `HamburgerMenu` to restore stability and fix the `ScreenStackError`. Other dialogs retain their new rounded borders and titles.

## Changes Reverted

### Python Logic
- [menu.py](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/menu.py):
    - Removed the `Vertical` wrapper and `border_title` from `HamburgerMenu`.
    - Removed the `on_mount` method.

### Stylesheet
- [style.tcss](file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/style.tcss): Removed all CSS rules specific to `HamburgerMenu`.

## Verification Results
- The Hamburger Menu (`F12`) now opens correctly as a full-screen overlay list.
- Selecting items from the menu works again without crashing the application.
- Git, SSH, and Input dialogs still feature the updated rounded corner style.

render_diffs(file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/menu.py)
render_diffs(file:///wsl.localhost/Ubuntu/home/vp/retrocode/src/retrocode/style.tcss)
