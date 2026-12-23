from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter, QVBoxLayout, QWidget

from src.gui.widgets.chat_send_box import ChatSendBox


class ChatWidget(QWidget):
    """Готовый виджет чата: область сообщений и поле отправки.

    В варианте SEPARATE между сообщениями и полем отправки есть сплиттер,
    в JOINED они составляют единую панель без сплиттера.
    """

    SEPARATE = "separate"
    JOINED = "joined"
    _HANDLE_WIDTH = 4
    _SEPARATE_CHAT_MIN_HEIGHT = 150
    _JOINED_CHAT_MIN_HEIGHT = 70
    _JOINED_SEND_HEIGHT = 145
    _MAX_WIDGET_HEIGHT = 16777215

    def __init__(
        self,
        parent=None,
        variant: str = SEPARATE,
        chat: QWidget = None,
        send_box: ChatSendBox = None,
    ):
        super().__init__(parent)
        self.setObjectName("chatWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._variant = self.SEPARATE
        self.dialog_box = None
        self.send_box = send_box or ChatSendBox()
        self._chat_placeholder = QWidget(self)
        self._chat_placeholder.setMinimumHeight(self._SEPARATE_CHAT_MIN_HEIGHT)

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

        self.splitter = QSplitter(Qt.Orientation.Vertical, self)
        self.splitter.setObjectName("chatSplitter")
        self.splitter.setHandleWidth(self._HANDLE_WIDTH)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.hide()

        self._prepare_send_box()
        self.set_variant(variant)
        if chat is not None:
            self.attach_chat(chat)

    @property
    def variant(self) -> str:
        return self._variant

    def _active_chat_area(self):
        if self.dialog_box is not None:
            return self.dialog_box
        return self._chat_placeholder

    @staticmethod
    def _detach_widget(widget: QWidget, layout: QVBoxLayout, splitter: QSplitter):
        if widget is None:
            return
        if layout.indexOf(widget) != -1:
            layout.removeWidget(widget)
        if widget.parentWidget() is layout.parentWidget() or (
            widget.parentWidget() is splitter
        ):
            widget.setParent(None)

    def _relayout(self):
        chat_area = self._active_chat_area()
        for widget in (chat_area, self.send_box):
            self._detach_widget(widget, self._layout, self.splitter)
        self._layout.removeWidget(self.splitter)

        if self._variant == self.SEPARATE:
            self.splitter.addWidget(chat_area)
            self.splitter.addWidget(self.send_box)
            self.splitter.setStretchFactor(0, 1)
            self.splitter.setStretchFactor(1, 0)
            self.splitter.show()
            self._layout.addWidget(self.splitter)
        else:
            self.splitter.hide()
            self._layout.addWidget(chat_area, 1)
            self._layout.addWidget(self.send_box, 0)

    def _is_chat_attached(self, dialog_box: QWidget) -> bool:
        if dialog_box is None:
            return False
        if self._variant == self.SEPARATE:
            return dialog_box.parentWidget() is self.splitter
        return dialog_box.parentWidget() is self

    def attach_chat(self, dialog_box: QWidget):
        """Подключает область сообщений (общий DialogBox приложения)."""
        if self._is_chat_attached(dialog_box):
            self.dialog_box = dialog_box
            self._prepare_dialog_box()
            self._apply_variant()
            dialog_box.show()
            return

        if self.dialog_box is not None and self.dialog_box is not dialog_box:
            self._detach_widget(self.dialog_box, self._layout, self.splitter)

        if self._chat_placeholder is not None:
            self._detach_widget(self._chat_placeholder, self._layout, self.splitter)
            self._chat_placeholder.deleteLater()
            self._chat_placeholder = None

        self.dialog_box = dialog_box
        if dialog_box is None:
            self._apply_variant()
            return

        dialog_box.setParent(None)
        if self._variant == self.SEPARATE:
            self.splitter.insertWidget(0, dialog_box)
            self.splitter.setStretchFactor(0, 1)
            self.splitter.setStretchFactor(1, 0)
        else:
            self._layout.insertWidget(0, dialog_box, 1)
        self._prepare_dialog_box()
        self._apply_variant()
        self._apply_default_sizes()
        dialog_box.show()

    def set_variant(self, variant: str):
        if variant not in (self.SEPARATE, self.JOINED):
            raise ValueError(f"Неизвестный вариант чата: {variant}")
        self._variant = variant
        self._relayout()
        self._apply_variant()
        self._apply_default_sizes()

    def _prepare_send_box(self):
        self.send_box.chats_send_box_lay.setContentsMargins(0, 0, 0, 0)

    def _prepare_dialog_box(self):
        dialog_box = self.dialog_box
        if dialog_box is None:
            return
        if hasattr(dialog_box, "dialog_box_lay"):
            dialog_box.dialog_box_lay.setContentsMargins(0, 0, 0, 0)

    def _apply_variant(self):
        self.setProperty("chatVariant", self._variant)
        min_height = (
            self._JOINED_CHAT_MIN_HEIGHT
            if self._variant == self.JOINED
            else self._SEPARATE_CHAT_MIN_HEIGHT
        )
        if self._chat_placeholder is not None:
            self._chat_placeholder.setMinimumHeight(min_height)
        if self.dialog_box is not None:
            self.dialog_box.setMinimumHeight(min_height)

        if self._variant == self.JOINED:
            self.send_box.setFixedHeight(self._JOINED_SEND_HEIGHT)
        else:
            self.send_box.setMinimumHeight(0)
            self.send_box.setMaximumHeight(self._MAX_WIDGET_HEIGHT)

        widgets = [
            self,
            self.send_box.main_frame,
            self.send_box.chat_send_input,
        ]
        if self.dialog_box is not None and hasattr(self.dialog_box, "main_frame"):
            widgets.append(self.dialog_box.main_frame)

        for widget in widgets:
            widget.setProperty("chatVariant", self._variant)
            self._repolish(widget)

    def _apply_default_sizes(self):
        if self._variant != self.SEPARATE:
            return
        send_height = self.send_box.sizeHint().height()
        total_height = self.splitter.height()
        if total_height > send_height + self._HANDLE_WIDTH:
            self.splitter.setSizes(
                [total_height - send_height - self._HANDLE_WIDTH, send_height]
            )

    @staticmethod
    def _repolish(widget: QWidget):
        style = widget.style()
        if style is not None:
            style.unpolish(widget)
            style.polish(widget)
        widget.update()
