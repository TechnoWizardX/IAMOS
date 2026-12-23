from PySide6.QtWidgets import QVBoxLayout

from src.gui.pages.base_page import ContentPageWidget
from src.gui.widgets.chat_widget import ChatWidget


class BaseInputPage(ContentPageWidget):
    CHAT_VARIANT = ChatWidget.SEPARATE

    def __init__(self):
        super().__init__()
        self.dialog_box = None
        self.chat_widget = ChatWidget(variant=self.CHAT_VARIANT)
        self.send_box = self.chat_widget.send_box
        self._setup_layout()

    def _setup_layout(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.chat_widget)

    def attach_chat(self, dialog_box):
        """Помещает общий чат в виджет текущей страницы."""
        if self.dialog_box is dialog_box and dialog_box.parentWidget() is self.chat_widget:
            return
        self.dialog_box = dialog_box
        self.chat_widget.attach_chat(dialog_box)
