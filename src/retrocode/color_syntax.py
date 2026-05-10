import re
from rich.text import Text
from textual.widgets import TextArea

HIGHLIGHT_RULES = [
    (re.compile(r"\b(def|class|if|else|elif|for|while|return|import|from|as|try|except|finally|with|yield|lambda|pass|break|continue|global|nonlocal|assert|raise|del|in|is|not|and|or)\b"), "bold #ff79c6"),
    (re.compile(r"\".*?\"|'.*?'"), "#f1fa8c"),
    (re.compile(r"#.*"), "#6272a4"),
    (re.compile(r"\b\d+(\.\d+)?\b"), "#bd93f9"),
]

def highlight_code(text: str) -> Text:
    rich_text = Text(text)
    for pattern, style in HIGHLIGHT_RULES:
        for match in pattern.finditer(text):
            start, end = match.span()
            rich_text.stylize(style, start, end)
    return rich_text

class RetroEditor(TextArea):
    def render(self):
        # Lấy nội dung hiện tại
        content = self.text
        # Trả về Rich.Text đã highlight
        return highlight_code(content)

    def on_textarea_changed(self, event: TextArea.Changed) -> None:
        # Buộc vẽ lại khi gõ
        self.refresh()