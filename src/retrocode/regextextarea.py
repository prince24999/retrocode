# src/retrocode/regextextarea.py
import re
from rich.style import Style
from textual._text_area_theme import TextAreaTheme
from textual.widgets import TextArea
from textual.events import MouseDown, MouseMove, MouseUp, Key
from textual.widgets.text_area import Selection
from textual.message import Message
from textual import on
import asyncio

class LSPRequest(Message):
    def __init__(self, request_type: str, location: tuple[int, int]):
        super().__init__()
        self.request_type = request_type # "completion"
        self.location = location

class RegexTextArea(TextArea):
    """TextArea highlighted with regex, maintains core Textual for smooth scroll/focus."""

    # Python pattern
    python_pattern = re.compile(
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

    # C++ pattern
    cpp_pattern = re.compile(
        r"(?P<comment>//.*$|/\*[\s\S]*?\*/)"
        r"|(?P<string>\"[^\"\n]*\"|'[^'\n]*')"
        r"|(?P<preprocessor>#\s*\w+)"
        r"|(?P<keyword>\b(if|else|for|while|do|switch|case|default|break|continue|return|goto|sizeof|typedef|struct|union|enum|class|public|protected|private|template|typename|virtual|override|final|friend|inline|static|const|volatile|extern|register|auto|register|unsigned|signed|short|long|int|float|double|char|bool|void|true|false|nullptr|namespace|using|new|delete|try|catch|throw|this|typeid|static_cast|dynamic_cast|const_cast|reinterpret_cast|decltype|noexcept|constexpr|consteval|constinit|concept|requires)\b)"
        r"|(?P<constant>\b[A-Z_][A-Z0-9_]*\b)"
        r"|(?P<attribute>\b\w+(?=\.|->|::))"
        r"|(?P<number>\b\d+(\.\d+)?\b)"
    )

    # Rust pattern
    rust_pattern = re.compile(
        r"(?P<comment>//.*$|/\*[\s\S]*?\*/)"
        r"|(?P<string>\"[^\"\n]*\"|'[^'\n]*')"
        r"|(?P<keyword>\b(as|async|await|break|const|continue|crate|dyn|else|enum|extern|false|fn|for|if|impl|in|let|loop|match|mod|move|mut|pub|ref|return|self|Self|static|struct|super|trait|true|type|union|unsafe|use|where|while|yield|abstract|become|box|do|final|macro|override|priv|typeof|unsized|virtual|pure|reflect)\b)"
        r"|(?P<macro>\b\w+!)"
        r"|(?P<constant>\b[A-Z_][A-Z0-9_]*\b)"
        r"|(?P<attribute>\b\w+(?=\.|::))"
        r"|(?P<number>\b\d+(\.\d+)?\b)"
    )

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        # Initialize mouse drag state for selection (Mouse Drag Select)
        self._drag_selecting = False
        self._drag_start_location = None
        self._lsp_timer = None
        self.language = "python"

    def on_mouse_down(self, event: MouseDown) -> None:
        target_location = self.get_target_document_location(event.offset)
        self.cursor_location = target_location
        self._drag_selecting = True
        self._drag_start_location = target_location
        self.selection = Selection(target_location, target_location)
        event.stop()

    def on_mouse_move(self, event: MouseMove) -> None:
        if self._drag_selecting and self._drag_start_location is not None:
            current_location = self.get_target_document_location(event.offset)
            self.selection = Selection(self._drag_start_location, current_location)
            self.cursor_location = current_location
            event.stop()

    def on_mouse_up(self, event: MouseUp) -> None:
        self._drag_selecting = False
        self._drag_start_location = None
        event.stop()

    def _build_highlight_map(self) -> None:
        self._line_cache.clear()
        highlights = self._highlights
        highlights.clear()
        full_text = "\n".join(self.document.lines)

        if self.language == "python":
            pattern = self.python_pattern
        elif self.language == "cpp":
            pattern = self.cpp_pattern
        elif self.language == "rust":
            pattern = self.rust_pattern
        else:
            pattern = self.python_pattern

        if self.language == "python":
            triple_pattern = re.compile(r"\"\"\"[\s\S]*?\"\"\"|'''[\s\S]*?'''")
        else:
            triple_pattern = re.compile(r"/\*[\s\S]*?\*/")

        def char_to_byte(text: str, idx: int) -> int:
            return len(text[:idx].encode("utf-8"))

        def index_to_row_col(flat_idx: int) -> tuple[int, int]:
            current_chars = 0
            for r, line in enumerate(self.document.lines):
                line_len = len(line)
                if flat_idx <= current_chars + line_len:
                    char_col = flat_idx - current_chars
                    return r, char_to_byte(line, char_col)
                current_chars += line_len + 1
            last_line = self.document.lines[-1]
            return len(self.document.lines) - 1, len(last_line.encode("utf-8"))

        # Multi-line string / comment
        for m in triple_pattern.finditer(full_text):
            start, end = m.span()
            row_start, col_start = index_to_row_col(start)
            row_end, col_end = index_to_row_col(end)
            kind = "comment" if self.language == "cpp" else "string"
            if row_start == row_end:
                highlights[row_start].append((col_start, col_end, kind))
            else:
                highlights[row_start].append((col_start, len(self.document.lines[row_start].encode("utf-8")), kind))
                for r in range(row_start + 1, row_end):
                    highlights[r].append((0, len(self.document.lines[r].encode("utf-8")), kind))
                highlights[row_end].append((0, col_end, kind))

        # Single-line patterns
        for row, line in enumerate(self.document.lines):
            line_bytes_len = len(line.encode("utf-8"))
            if row in highlights and any(s == 0 and e == line_bytes_len for s, e, _ in highlights[row]):
                continue
            for m in pattern.finditer(line):
                kind = m.lastgroup
                if not kind:
                    continue
                start_char, end_char = m.span(kind)
                start = char_to_byte(line, start_char)
                end = char_to_byte(line, end_char)

                if row in highlights and any(s <= start < e for s, e, _ in highlights[row]):
                    continue
                if kind == "comment":
                    highlights[row].append((start, end if self.language == "cpp" else line_bytes_len, "comment"))
                elif kind == "string":
                    highlights[row].append((start, end, "string"))
                elif kind in ("keyword", "decorator", "preprocessor"):
                    highlights[row].append((start, end, "keyword"))
                elif kind == "macro":
                    highlights[row].append((start, end, "function"))
                elif kind == "function":
                    highlights[row].append((start, start + 3, "keyword"))
                    f_start, f_end = m.span("func_name")
                    if f_start != -1:
                        highlights[row].append((char_to_byte(line, f_start), char_to_byte(line, f_end), "function"))
                elif kind == "class_def":
                    highlights[row].append((start, start + 5, "keyword"))
                    c_start, c_end = m.span("class_name")
                    if c_start != -1:
                        highlights[row].append((char_to_byte(line, c_start), char_to_byte(line, c_end), "class"))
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

    def _trigger_lsp(self) -> None:
        """Helper to send the message to the App."""
        self.post_message(LSPRequest("completion", self.cursor_location))

    def _on_key(self, event: Key) -> None:
        # Cancel any pending timer whenever a key is pressed
        if self._lsp_timer:
            self._lsp_timer.stop()
            self._lsp_timer = None

        # 0. Handle Navigation if Completion Menu is visible
        try:
            menu = self.app.query_one("#completion_menu")
            if menu.display:
                if event.key == "up":
                    menu.action_cursor_up()
                    event.stop()
                    return
                elif event.key == "down":
                    menu.action_cursor_down()
                    event.stop()
                    return
                elif event.key == "enter":
                    menu.action_select()
                    event.stop()
                    event.prevent_default()
                    return
                elif event.key == "escape":
                    menu.display = False
                    self.focus() # Đảm bảo focus vẫn ở editor
                    event.stop()
                    return
                elif event.key == "backspace":
                    menu.display = False
                    # Không stop event để TextArea xử lý việc xóa
        except Exception:
            pass

        # 1. Trigger immediately on '.' or '->' or '::'
        if event.key == "full_stop":
            self._trigger_lsp()
        
        elif self.language == "cpp" and event.key == "greater_than_sign":
            # Check if it's '->'
            line = self.document.get_line(self.cursor_location[0])
            if self.cursor_location[1] > 0 and line[self.cursor_location[1]-1] == "-":
                self._trigger_lsp()

        elif (self.language == "cpp" or self.language == "rust") and event.key == "colon":
            # Check if it's '::'
            line = self.document.get_line(self.cursor_location[0])
            if self.cursor_location[1] > 0 and line[self.cursor_location[1]-1] == ":":
                self._trigger_lsp()
        
        # 2. Trigger on Space if after certain keywords (Python/C++/Rust)
        elif event.key == "space":
            line = self.document.get_line(self.cursor_location[0])
            prefix = line[:self.cursor_location[1]].strip()
            if self.language == "python":
                keywords = ["import", "from", "class", "def", "return", "yield", "raise", "as"]
            elif self.language == "cpp":
                keywords = ["using", "namespace", "class", "struct", "new", "public", "private", "protected"]
            elif self.language == "rust":
                keywords = ["use", "mod", "struct", "enum", "trait", "impl", "fn", "let"]
            else:
                keywords = []
            
            if any(prefix.endswith(k) for k in keywords):
                self._trigger_lsp()
        
        # 3. Debounced trigger for alphanumeric characters or backspace (typing/deleting words)
        elif event.key == "backspace" or (len(event.key) == 1 and (event.key.isalnum() or event.key == "_")):
            # Wait 300ms of inactivity before requesting LSP
            self._lsp_timer = self.set_timer(0.3, self._trigger_lsp)

        # Let the default TextArea handle the key (don't stop event)

def make_regex_theme() -> TextAreaTheme:
    return TextAreaTheme(
        name="regex_theme",
        base_style=Style(color="#EEEEEE", bgcolor="#0000AA"),

        cursor_style=Style(color="#FFFF55", reverse=True, blink2=True, underline=True),
        selection_style=Style(color="#000000", bgcolor="#AAAAAA"),
        cursor_line_style=Style(bgcolor="#000080"),
        syntax_styles={
            "keyword": Style(color="#FFFF55", bold=True),
            "string": Style(color="#55FFFF"),
            "comment": Style(color="#888888", italic=True),
            "number": Style(color="#55FF55"),
            "function": Style(color="#FF3300", bold=True),
            "class": Style(color="#8F0051", bold=True),
        },
    )
