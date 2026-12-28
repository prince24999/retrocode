# RetroCode
<img width="1892" height="977" alt="retrocode" src="https://github.com/user-attachments/assets/a180afb3-f2cd-4e6b-87e9-ae2b55777ec6" />

RetroCode is a retro terminal IDE built with Python and Textual, inspired by classic Turbo C styling (`style.tcss`), bringing local and remote SSH editing, Git workflows, LSP autocomplete, and Gemini streaming chat into one keyboard-driven workspace. It supports browsing local folders or switching to SSH (`SSHDialog`) with sudo detection and remote file read/write, editing with regex syntax highlighting (`RegexTextArea`) for Python, C/C++, and Rust, LSP autocomplete (`pylsp` for local/`pyright` for SSH, `clangd`/`ccls`, `rust-analyzer`) with a popup menu, modal Git dialogs (status, init, clone, commit, push, pull, remote, HTTPS credentials), and a toggleable Gemini chat panel with SSE streaming and model fetching (`AIConfigDialog`).

Install in an isolated environment with `pipx` (avoid system `pip`):

```bash
sudo apt update && sudo apt install -y pipx sshpass xclip wl-clipboard
pipx ensurepath
pipx install https://github.com/prince24999/retrocode/releases/download/0.1.0/retrocode-0.1.0-py3-none-any.whl
pipx install python-lsp-server
# Or download the .whl from Releases -> Assets:
# pipx install ./retrocode-0.1.0-py3-none-any.whl
# sudo ln -sf /home/$(whoami)/.local/bin/rcode /usr/local/bin/rcode (if need sudo permission)
# Upgrade / uninstall:
# pipx install --force ./retrocode-0.1.0-py3-none-any.whl
# pipx uninstall retrocode
```

- Launch with `rcode` or `sudo rcode` from any directory (`F1` Gemini chat, `F2` Save, `F3` Explorer, `F4` Terminal placeholder, `F5` Copy, `F7` Paste, `F10` Quit, `F12` Menu, `Ctrl+F11` SSH). 
- Configure Gemini via **Menu -> AI Config** (`ai_config.json` is currently read/written relative to the package directory), check `log_to_file` for diagnostics, and prefer SSH keys over `sshpass` on hardened hosts.
- Build wheels from the `src/` layout with `python -m build --wheel` or `uv build --wheel`. Licensed under Apache-2.0.

## Support

If you find **RetroCode** useful, you can support its development via PayPal (supports PayPal account or card checkout depending on region):

[![Buy Me a Coffee via PayPal](https://img.shields.io/badge/PayPal-Buy%20Me%20a%20Coffee-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://www.paypal.com/ncp/payment/8F6J8WM736VSS)

Or scan the QR code:
<img width="500" height="561" alt="Retrocode-qrcode" src="https://github.com/user-attachments/assets/08155391-ee3e-4ade-a66f-ad39eb4b8bba" />
