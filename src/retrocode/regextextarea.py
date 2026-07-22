# src/retrocode/regextextarea.py
import re
from rich.style import Style
from textual._text_area_theme import TextAreaTheme
from textual.widgets import TextArea
from textual.events import MouseDown, MouseMove, MouseUp
from textual.widgets.text_area import Selection

class RegexTextArea(TextArea):
    """TextArea highlighted with regex, maintains core Textual for smooth scroll/focus."""

    # Master pattern excluding triple_string to avoid conflicts
    master_pattern = re.compile(
        r"(?P<comment>#.*$)"  # Match to end of line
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
        # Initialize mouse drag state for selection (Mouse Drag Select)
        self._drag_selecting = False
        self._drag_start_location = None

    def on_mouse_down(self, event: MouseDown) -> None:
        """Capture mouse down event to set selection starting point"""
        # FIX: Pass event.offset (or tuple (event.x, event.y)) to function
        target_location = self.get_target_document_location(event.offset)

        self.cursor_location = target_location
        self._drag_selecting = True
        self._drag_start_location = target_location

        # Reset selection to empty at click point
        self.selection = Selection(target_location, target_location)
        event.stop()

    def on_mouse_move(self, event: MouseMove) -> None:
        """Capture mouse move (Drag) to continuously update selection"""
        if self._drag_selecting and self._drag_start_location is not None:
            # FIX: Pass event.offset to function instead of separate x, y
            current_location = self.get_target_document_location(event.offset)

            # Continuously update selection from start to current point
            self.selection = Selection(self._drag_start_location, current_location)
            self.cursor_location = current_location
            event.stop()

    def on_mouse_up(self, event: MouseUp) -> None:
        """Release mouse to end text selection process"""
        self._drag_selecting = False
        self._drag_start_location = None
        event.stop()

    def _build_highlight_map(self) -> None:
        """Build precise highlight map, fixing trailing flickers and non-ASCII comments."""
        self._line_cache.clear()
        highlights = self._highlights
        highlights.clear()

        # --- STEP 1: HANDLE TRIPLE STRINGS (Multiline) USING STANDARD COUNTING ---
        full_text = "\n".join(self.document.lines)
        triple_pattern = re.compile(r"\"\"\"[\s\S]*?\"\"\"|'''[\s\S]*?'''")

        # Function to translate flat index to (row, col) coordinates for Textual
        def index_to_row_col(flat_idx: int) -> tuple[int, int]:
            current_bytes = 0
            for r, line in enumerate(self.document.lines):
                line_len = len(line)
                if flat_idx <= current_bytes + line_len:
                    return r, flat_idx - current_bytes
                current_bytes += line_len + 1  # add 1 for '\n' character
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

        # --- STEP 2: SCAN REMAINING TOKENS LINE BY LINE ---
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
        # Nền xanh navy/xanh DOS, chữ cơ bản màu trắng mờ/vàng
        base_style=Style(color="#FFFFFF", bgcolor="#102054"),

        # Con trỏ kiểu Block ngược màu nhấp nháy đúng chất DOS
        cursor_style=Style(color="#102054", bgcolor="#FFFF00", bold=True),

        # Bôi đen kiểu Turbo C (Chữ đen, nền xám/trắng)
        selection_style=Style(color="#000000", bgcolor="#A8A8A8"),

        # Line hiện tại sáng hơn một chút
        cursor_line_style=Style(bgcolor="#182B68"),

        # Bảng màu Syntax Highlight chuẩn DOS
        syntax_styles={
            "keyword": Style(color="#FFFFFF", bold=True),      # def, class, return -> Trắng đậm
            "string": Style(color="#55FFFF"),                 # "strings" -> Xanh Cyan
            "comment": Style(color="#A8A8A8", italic=True),    # # comments -> Xám
            "number": Style(color="#55FF55"),                 # 1234 -> Xanh lá nhạt
            "function": Style(color="#FFFF00", bold=True),    # tên_ham() -> Vàng
            "class": Style(color="#FFFFFF", bold=True),       # Tên class -> Trắng đậm
            "constant": Style(color="#55FF55"),               # Hằng số -> Xanh lá
            "attribute": Style(color="#FFFF00"),              # Thuộc tính -> Vàng
        },
    )
