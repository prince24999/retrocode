# src/retrocode/small_button.py
from textual.widget import Widget
from textual.message import Message
from textual.geometry import Size
from textual.reactive import reactive
from textual.content import Content, ContentText
from rich.cells import cell_len
from rich.console import RenderableType
from typing_extensions import Self
import rich.repr


class SmallButton(Widget, can_focus=True):
    """Một nút bấm nhỏ gọn độc lập hoàn toàn với Button gốc, kế thừa trực tiếp từ Widget."""

    DEFAULT_CSS = """
    SmallButton {
        width: 100%;
        min-width: 8;
        height: 1;
        text-align: center;
        content-align: center middle;
        pointer: pointer;
        padding: 0 1;
        border: none;
        background: green;
        color: black;
        margin-bottom: 1;
        margin-top: 1;
 
        &:disabled { color: auto 40%; background: $surface-darken-2; pointer: not-allowed; }
        
        /* Các biến thể màu sắc */
        &.-primary { color: $primary; }
        &.-success { color: $success; }
        &.-warning { color: $warning; }
        &.-error   { color: $error; }
    }
    """

    label: reactive[ContentText] = reactive[ContentText](Content.empty())
    variant = reactive("default", init=False)

    # Đổi tên class này từ Pressed thành ButtonPressed
    class Pressed(Message): 
        bubble = True
        """Message phát ra khi SmallButton được nhấn"""
        def __init__(self, button: "SmallButton") -> None:
            self.button = button
            super().__init__()

    def __init__(
        self,
        label: str = "",
        variant: str = "default",
        *,
        id: str | None = None,
        disabled: bool = False,
    ):
        super().__init__(id=id, disabled=disabled)
        self.variant = variant
        self.set_reactive(SmallButton.label, Content.from_text(label))

    def get_content_width(self, container: Size, viewport: Size) -> int:
        assert isinstance(self.label, Content)
        try:
            return max([cell_len(line) for line in self.label.plain.splitlines()]) + 4
        except ValueError:
            return 4

    def watch_variant(self, old_variant: str, variant: str):
        self.remove_class(f"-{old_variant}")
        self.add_class(f"-{variant}")

    def render(self):
        return self.label

    # Bắt sự kiện Click chuột
    async def _on_click(self, event) -> None:
        event.stop()
        if not self.has_class("-active") and not self.disabled:
            self.press()

    # Bắt sự kiện ấn phím Enter khi đang focus
    async def _on_key(self, event) -> None:
        if event.key == "enter" and not self.disabled:
            event.stop()
            self.press()

    def press(self) -> Self:
        if self.disabled or not self.display:
            return self
        self.add_class("-active")
        self.set_timer(0.1, lambda: self.remove_class("-active"))
        self.post_message(SmallButton.Pressed(self)) 
        return self