import re
from rich.style import Style
from textual._text_area_theme import TextAreaTheme
from textual.widgets import TextArea
from textual.events import MouseDown, MouseMove, MouseUp
from textual.widgets.text_area import Selection

class RegexTextArea(TextArea):
    """TextArea highlight bằng regex, giữ nguyên core Textual nên scroll/focus cực mượt."""

    # Pattern master không chứa triple_string để tránh tranh chấp
    master_pattern = re.compile(
        r"(?P<comment>#.*$)"  # Ăn sạch đến cuối dòng
        r"|(?P<string>\"[^\"\n]*\"|'[^'\n]*')"
        r"|(?P<decorator>^@\w+)"
        r"|(?P<function>\bdef\s+(?P<func_name>[a-zA-Z_]\w*))"
        r"|(?P<class_def>\bclass\s+(?P<class_name>[a-zA-Z_]\w*))"
        r"|(?P<keyword>\b(from|def|class|if|else|elif|for|while|return|import|as|try|except|finally|with|yield|lambda|pass|break|continue|in|is|not|and|or|True|False|None|print|async|await|assert|del|global|nonlocal|raise|self|cls)\b)"
        r"|(?P<constant>\b[A-Z_][A-Z0-9_]*\b)"
        r"|(?P<attribute>\b\w+(?=\.))"
        r"|(?P<number>\b\d+(\.\d+)?\b)"
    )

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        # Khởi tạo trạng thái kéo chuột để bôi đen (Mouse Drag Select)
        self._drag_selecting = False
        self._drag_start_location = None

    def on_mouse_down(self, event: MouseDown) -> None:
        """Bắt sự kiện click chuột xuống để đặt điểm đầu bôi đen"""
        # SỬA LỖI: Truyền event.offset (hoặc tuple (event.x, event.y)) vào hàm
        target_location = self.get_target_document_location(event.offset)
        
        self.cursor_location = target_location
        self._drag_selecting = True
        self._drag_start_location = target_location
        
        # Đưa vùng chọn về trạng thái rỗng tại điểm click
        self.selection = Selection(target_location, target_location)
        event.stop()

    def on_mouse_move(self, event: MouseMove) -> None:
        """Bắt sự kiện rê chuột (Drag) để cập nhật vùng chọn liên tục"""
        if self._drag_selecting and self._drag_start_location is not None:
            # SỬA LỖI: Truyền event.offset vào hàm thay vì x, y tách rời
            current_location = self.get_target_document_location(event.offset)
            
            # Liên tục cập nhật vùng bôi đen từ điểm bắt đầu đến điểm hiện tại
            self.selection = Selection(self._drag_start_location, current_location)
            self.cursor_location = current_location
            event.stop()

    def on_mouse_up(self, event: MouseUp) -> None:
        """Nhả chuột để kết thúc quá trình bôi đen text"""
        self._drag_selecting = False
        self._drag_start_location = None
        event.stop()

    def _build_highlight_map(self) -> None:
        """Xây dựng bản đồ highlight chính xác tuyệt đối, sửa lỗi nháy cuối và comment tiếng Việt."""
        self._line_cache.clear()
        highlights = self._highlights
        highlights.clear()

        # --- BƯỚC 1: XỬ LÝ TRIPLE STRING (Mutiline) BẰNG CƠ CHẾ ĐẾM CHUẨN ---
        full_text = "\n".join(self.document.lines)
        triple_pattern = re.compile(r"\"\"\"[\s\S]*?\"\"\"|'''[\s\S]*?'''")

        # Hàm dịch chuyển chỉ số index phẳng sang tọa độ (dòng, cột) của Textual
        def index_to_row_col(flat_idx: int) -> tuple[int, int]:
            current_bytes = 0
            for r, line in enumerate(self.document.lines):
                line_len = len(line)
                if flat_idx <= current_bytes + line_len:
                    return r, flat_idx - current_bytes
                current_bytes += line_len + 1  # cộng 1 cho ký tự '\n'
            return len(self.document.lines) - 1, len(self.document.lines[-1])

        for m in triple_pattern.finditer(full_text):
            start, end = m.span()
            row_start, col_start = index_to_row_col(start)
            row_end, col_end = index_to_row_col(end)

            if row_start == row_end:
                highlights[row_start].append((col_start, col_end, "string"))
            else:
                highlights[row_start].append(
                    (col_start, len(self.document.lines[row_start]), "string")
                )
                for r in range(row_start + 1, row_end):
                    highlights[r].append((0, len(self.document.lines[r]), "string"))
                highlights[row_end].append((0, col_end, "string"))

        # --- BƯỚC 2: QUÉT CÁC TOKEN CÒN LẠI TRÊN TỪNG DÒNG ---
        for row, line in enumerate(self.document.lines):
            if row in highlights and any(
                s == 0 and e == len(line) for s, e, _ in highlights[row]
            ):
                continue

            for m in self.master_pattern.finditer(line):
                kind = m.lastgroup
                if not kind:
                    continue

                start, end = m.span(kind)

                if row in highlights and any(
                    s <= start < e for s, e, _ in highlights[row]
                ):
                    continue

                if kind == "comment":
                    highlights[row].append((start, len(line), "comment"))
                elif kind == "string":
                    highlights[row].append((start, end, "string"))
                elif kind == "keyword" or kind == "decorator":
                    highlights[row].append((start, end, "keyword"))
                elif kind == "function":
                    highlights[row].append((start, start + 3, "keyword"))
                    f_start, f_end = m.span("func_name")
                    if f_start != -1:
                        highlights[row].append((f_start, f_end, "function"))
                elif kind == "class_def":
                    highlights[row].append((start, start + 5, "keyword"))
                    c_start, c_end = m.span("class_name")
                    if c_start != -1:
                        highlights[row].append((c_start, c_end, "class"))
                elif kind == "constant":
                    highlights[row].append((start, end, "constant"))
                elif kind == "attribute":
                    highlights[row].append((start, end, "attribute"))
                elif kind == "number":
                    highlights[row].append((start, end, "number"))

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
        base_style=Style(color="#FFFFFF", bgcolor="#0000AA"),
        gutter_style=Style(color="#00FFFF", bgcolor="#0000AA"),
        cursor_style=Style(color="#FFFF55", reverse=True, blink2=True),
        selection_style=Style(color="#000000", bgcolor="#AAAAAA"),
        cursor_line_style=Style(bgcolor="#000080"),
        syntax_styles={
            "keyword": Style(color="#FFFF55", bold=True),
            "string": Style(color="#00FF00"),
            "comment": Style(color="#747474", italic=True),
            "number": Style(color="#850066"),
            "function": Style(color="#FF7300", bold=True),
            "class": Style(color="#FF7300", bold=True),
        },
    )