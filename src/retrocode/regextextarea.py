import re
from textual.widgets import TextArea
from textual._text_area_theme import TextAreaTheme
from rich.style import Style
from pygments.styles import get_style_by_name
from rich.segment import Segment


class RegexTextArea(TextArea):
    """TextArea highlight bằng regex, không dùng tree-sitter."""

    def _build_highlight_map(self) -> None:
        self._line_cache.clear()
        highlights = self._highlights
        highlights.clear()

        for row, line in enumerate(self.document.lines):

            # --- Comments ---
            # m = re.search(r"#.*$", line)
            # if m:
            #     start, end = m.span()
            #     highlights[row].append((start, end, "comment"))
            #     continue  # nguyên dòng là comment, bỏ qua các regex khác

            # --- Strings (single/double/triple) ---
            # for m in re.finditer(
            #     r"(\"\"\".*?\"\"\"|\'\'\'.*?\'\'\'|\".*?\"|\'.*?\')", line
            # ):
            #     start, end = m.span()
            #     highlights[row].append((start, end, "string"))

            # --- Keywords ---
            for m in re.finditer(
                r"\b(self|False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)\b",
                line,
            ):
                start, end = m.span()
                highlights[row].append((start, end, "keyword"))

            # --- Function definitions ---
            for m in re.finditer(r"def\s+(\w+)", line):
                # highlight 'def'
                def_start, def_end = m.span(0)
                highlights[row].append((def_start, def_start + 3, "keyword"))
                # highlight tên hàm
                name_start, name_end = m.span(1)
                highlights[row].append((name_start, name_end, "function"))

            # --- Class definitions ---
            for m in re.finditer(r"class\s+(\w+)", line):
                # highlight 'class'
                class_start, class_end = m.span(0)
                highlights[row].append((class_start, class_start + 5, "keyword"))
                # highlight tên class
                name_start, name_end = m.span(1)
                highlights[row].append((name_start, name_end, "class"))

            # --- Decorators ---
            for m in re.finditer(r"^@\w+", line):
                start, end = m.span()
                highlights[row].append((start, end, "keyword"))

            # --- Numbers ---
            for m in re.finditer(r"\b\d+(\.\d+)?\b", line):
                start, end = m.span()
                highlights[row].append((start, end, "number"))

            # --- Words ending with '.' ---
            for m in re.finditer(r"\b\w+\.", line):
                start, end = m.span()
                highlights[row].append(
                    (start, end, "attribute")
                )  # bạn đặt tên style tùy ý

    def _render_cursor(self, line: str, style: Style) -> Segment:
        """Vẽ con trỏ dạng gạch dưới thay vì block."""
        return Segment("_", Style(color="red", bold=True))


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
            "comment": Style(color="#6D6D6D", italic=True),
            "string": Style(color="#ffff00"),
            "constant": Style(color="#0039B4", italic=True),
            "keyword": Style(color="#c25100", bold=True),
            "number": Style(color="#ff00ff"),
            "function": Style(color="#ffff00", bold=True),
            "class": Style(color="#ffff00", bold=True),
            "attribute": Style(color="#00ffff", bold=True),
        },
    )
