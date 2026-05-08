#main.py
from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, TextArea
from textual.containers import Container

class RetroCode(App):
    MOUSE_SUPPORT = True
    # 1. Định nghĩa phím tắt (y hệt Turbo C ngày xưa)
    BINDINGS = [
        ("f1", "ask_ai", "Help (AI)"),
        ("f2", "save", "Save"),
        ("f3", "open", "Open"),
        ("f10", "quit", "Quit"),
    ]

    # 2. Giao diện (Màu xanh huyền thoại)
    CSS = """
    Screen {
        background: #0000AA;
    }
    TextArea {
        width: 100%;
        height: 100%;
        background: #0000AA;
        color: #AAAAAA;
        border: double #FFFFFF;
        margin: 1 2;
    }
    Header {
        background: #AAAAAA;
        color: #000000;
    }
    Footer {
        background: #AAAAAA;
        color: #000000;
    }
    """

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        # TextArea là nơi bạn gõ code, hỗ trợ sẵn highlight cho Python
        yield TextArea.code_editor("", language="python", id="editor")
        yield Footer()

    # 3. Xử lý sự kiện khi bấm F1 (Gemini)
    def action_ask_ai(self) -> None:
        # Tạm thời chỉ thông báo, sau này mình sẽ gọi API Gemini ở đây
        self.notify("Đang gọi cụ đồ Gemini hỗ trợ...", title="RetroAI")

# QUAN TRỌNG: Phải có hàm main() này thì pipx mới gọi được
def main():
    app = RetroCode()
    app.run()

if __name__ == "__main__":
    main()