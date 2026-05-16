import re
from textual.widgets import TextArea
from textual._text_area_theme import TextAreaTheme
from rich.style import Style


class RegexTextArea(TextArea):
    """TextArea highlight bằng regex, không dùng tree-sitter."""

    # Đã tinh chỉnh thứ tự: Ưu tiên quét định nghĩa Hàm/Class trước Keyword để tránh nuốt mất tên hàm
    master_pattern = re.compile(
        r"(?P<comment>#.*)"
        r"|(?P<triple_string>\"\"\"[\s\S]*?\"\"\"|'''[\s\S]*?''')"
        r"|(?P<string>\"[^\"\n]*\"|'[^'\n]*')"
        r"|(?P<decorator>^@\w+)"
        r"|(?P<function>\bdef\s+(?P<func_name>[a-zA-Z_]\w*))"  # Đưa lên trước keyword
        r"|(?P<class_def>\bclass\s+(?P<class_name>[a-zA-Z_]\w*))"  # Đưa lên trước keyword
        r"|(?P<keyword>\b(from|def|class|if|else|elif|for|while|return|import|as|try|except|finally|with|yield|lambda|pass|break|continue|in|is|not|and|or|True|False|None|print|async|await|assert|del|global|nonlocal|raise|self|cls)\b)"
        r"|(?P<constant>\b[A-Z_][A-Z0-9_]*\b)"  # Tự động bắt BIẾN_VIẾT_HOA (Constant)
        r"|(?P<attribute>\b\w+(?=\.))"
        r"|(?P<number>\b\d+(\.\d+)?\b)"
    )

    def _index_to_rowcol(self, index: int) -> tuple[int, int]:
        """Chuyển offset toàn văn bản sang (row, col)."""
        text = "\n".join(self.document.lines)
        upto = text[:index]
        row = upto.count("\n")
        col = len(upto.split("\n")[-1])
        return row, col

    def _build_highlight_map(self) -> None:
        """Xây dựng bản đồ highlight chính xác, không trùng lấn vị trí."""
        self._line_cache.clear()
        highlights = self._highlights
        highlights.clear()

        # 1. Quét Triple String (nhiều dòng) trên toàn văn bản
        text = "\n".join(self.document.lines)
        triple_pattern = re.compile(r"\"\"\"[\s\S]*?\"\"\"|'''[\s\S]*?'''")

        for m in triple_pattern.finditer(text):
            start, end = m.span()
            row_start, col_start = self._index_to_rowcol(start)
            row_end, col_end = self._index_to_rowcol(end)

            if row_start == row_end:
                highlights[row_start].append((col_start, col_end, "string"))
            else:
                highlights[row_start].append(
                    (col_start, len(self.document.lines[row_start]), "string")
                )
                for r in range(row_start + 1, row_end):
                    highlights[r].append((0, len(self.document.lines[r]), "string"))
                highlights[row_end].append((0, col_end, "string"))

        # 2. Duyệt từng dòng để bóc tách các token còn lại
        for row, line in enumerate(self.document.lines):
            # Nếu dòng nằm trọn trong chuỗi nhiều dòng thì bỏ qua
            if row in highlights and any(
                s == 0 and e == len(line) for s, e, _ in highlights[row]
            ):
                continue

            for m in self.master_pattern.finditer(line):
                kind = m.lastgroup
                if not kind:
                    continue

                # Lấy tọa độ của nhóm cha được khớp
                start, end = m.span(kind)

                # Kiểm tra xem có bị đè bởi Triple String quét trước đó không
                if row in highlights and any(
                    s <= start < e for s, e, _ in highlights[row]
                ):
                    continue

                if kind == "comment":
                    highlights[row].append((start, end, "comment"))
                elif kind == "string":
                    highlights[row].append((start, end, "string"))
                elif kind == "keyword" or kind == "decorator":
                    highlights[row].append((start, end, "keyword"))

                elif kind == "function":
                    # Khớp nhóm 'function': chữ 'def' chiếm 3 ký tự đầu
                    highlights[row].append((start, start + 3, "keyword"))
                    # Bốc chính xác tọa độ của group con 'func_name'
                    f_start, f_end = m.span("func_name")
                    if f_start != -1:
                        highlights[row].append((f_start, f_end, "function"))

                elif kind == "class_def":
                    # Khớp nhóm 'class_def': chữ 'class' chiếm 5 ký tự đầu
                    highlights[row].append((start, start + 5, "keyword"))
                    # Bốc chính xác tọa độ của group con 'class_name'
                    c_start, c_end = m.span("class_name")
                    if c_start != -1:
                        highlights[row].append((c_start, c_end, "class"))

                elif kind == "constant":
                    highlights[row].append((start, end, "constant"))
                elif kind == "attribute":
                    highlights[row].append((start, end, "attribute"))
                elif kind == "number":
                    highlights[row].append((start, end, "number"))

            # Sắp xếp tăng dần bắt buộc để Textual hiển thị đúng mạch phân đoạn
            if row in highlights:
                highlights[row].sort(key=lambda x: x[0])

    def on_mount(self) -> None:
        self.theme = "regex_theme"
        self._build_highlight_map()

    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        self._build_highlight_map()
        self.refresh()


def make_regex_theme() -> TextAreaTheme:
    return TextAreaTheme(
        name="regex_theme",
        base_style=Style(color="#ffffff", bgcolor="#000000"),
        gutter_style=Style(color="#808080"),
        cursor_style=Style(
            color="#FFFF00",
            blink2=True,
            reverse=True,
        ),
        cursor_line_style=Style(bgcolor="#222222"),
        selection_style=Style(bgcolor="#444444"),
        syntax_styles={
            # Hoạt động 100% ổn định trên Termux
            "comment": Style(color="#6D6D6D", italic=True),
            "string": Style(color="#5b5b07"),
            "keyword": Style(
                color="#59d141", bold=True
            ),  # Xanh lá cây (if, def, class, self...)
            "attribute": Style(
                color="#00ffff", bold=True
            ),  # Xanh lam sáng (self.remote_host -> remote_host)
            "constant": Style(
                color="#0055ff", bold=True
            ),  # Xanh dương đậm cho các biến viết hoa (ENABLE_NOTIFICATIONS)
            "number": Style(color="#ff00ff"),  # Màu hồng tím cho số (0, 1, 3, 5...)
            "function": Style(
                color="#ffff00", bold=True
            ),  # Màu vàng sáng cho tên hàm (on_ready, _startup...)
            "class": Style(
                color="#ff0000", bold=True
            ),  # Màu đỏ cho tên lớp (RetroCode...)
        },
    )
