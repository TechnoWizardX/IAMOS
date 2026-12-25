import os
import sys
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QSplitter

from src.gui.widgets import chat_dialog
from src.gui.widgets.chat_widget import ChatWidget

_APP = QApplication.instance() or QApplication([])


class ChatWidgetTests(unittest.TestCase):
    def setUp(self):
        self._patcher = patch.object(
            chat_dialog, "load_chat_history_page", return_value=[]
        )
        self._patcher.start()
        self._widgets = []
        self._chats = []

    def tearDown(self):
        for widget in self._widgets:
            widget.close()
            widget.deleteLater()
        for chat in self._chats:
            chat.close()
            chat.deleteLater()
        _APP.processEvents()
        self._patcher.stop()

    def _chat(self):
        chat = chat_dialog.DialogBox()
        self._chats.append(chat)
        return chat

    def _widget(self, **kwargs):
        widget = ChatWidget(**kwargs)
        widget.resize(400, 500)
        self._widgets.append(widget)
        return widget

    def test_separate_variant_has_gap_and_independent_cards(self):
        widget = self._widget(variant=ChatWidget.SEPARATE)

        self.assertEqual(widget.variant, "separate")
        self.assertEqual(widget.property("chatVariant"), "separate")
        self.assertEqual(widget._layout.spacing(), 0)
        self.assertEqual(widget._layout.contentsMargins().left(), 0)
        self.assertEqual(widget._layout.indexOf(widget.splitter), 0)
        self.assertIsInstance(widget.splitter, QSplitter)
        self.assertEqual(
            widget.splitter.orientation(), Qt.Orientation.Vertical
        )
        self.assertEqual(widget.splitter.objectName(), "chatSplitter")
        self.assertEqual(widget.splitter.handleWidth(), 4)
        self.assertFalse(widget.splitter.childrenCollapsible())
        self.assertFalse(widget.splitter.isHidden())
        self.assertEqual(widget.splitter.indexOf(widget._chat_placeholder), 0)
        self.assertEqual(widget.splitter.indexOf(widget.send_box), 1)
        self.assertEqual(widget._chat_placeholder.minimumHeight(), 150)
        self.assertEqual(
            widget.send_box.chats_send_box_lay.contentsMargins().top(), 0
        )
        self.assertEqual(
            widget.send_box.main_frame.property("chatVariant"), "separate"
        )

    def test_attach_chat_in_separate_uses_splitter(self):
        widget = self._widget(variant=ChatWidget.SEPARATE)
        chat = self._chat()
        widget.show()

        widget.attach_chat(chat)
        _APP.processEvents()

        self.assertIsNone(widget._chat_placeholder)
        self.assertIs(chat.parentWidget(), widget.splitter)
        self.assertEqual(widget.splitter.indexOf(chat), 0)
        self.assertEqual(widget.splitter.indexOf(widget.send_box), 1)
        self.assertEqual(widget.dialog_box, chat)

    def test_attach_chat_in_joined_has_no_splitter(self):
        widget = self._widget(variant=ChatWidget.JOINED)
        chat = self._chat()
        widget.show()

        widget.attach_chat(chat)
        _APP.processEvents()

        self.assertIsNone(widget._chat_placeholder)
        self.assertIs(chat.parentWidget(), widget)
        self.assertTrue(widget.splitter.isHidden())
        self.assertEqual(widget._layout.indexOf(chat), 0)
        self.assertEqual(widget._layout.indexOf(widget.send_box), 1)
        self.assertEqual(widget.dialog_box, chat)

    def test_joined_variant_merges_background_without_gaps(self):
        widget = self._widget(variant=ChatWidget.JOINED)
        chat = self._chat()
        widget.attach_chat(chat)
        _APP.processEvents()

        self.assertEqual(widget.property("chatVariant"), "joined")
        self.assertEqual(widget._layout.spacing(), 0)
        self.assertEqual(widget._layout.contentsMargins().top(), 0)
        self.assertTrue(widget.splitter.isHidden())
        self.assertEqual(widget.splitter.count(), 0)
        self.assertEqual(chat.main_frame.property("chatVariant"), "joined")
        self.assertEqual(
            widget.send_box.main_frame.property("chatVariant"), "joined"
        )
        self.assertEqual(
            widget.send_box.chat_send_input.property("chatVariant"), "joined"
        )
        self.assertEqual(
            chat.dialog_box_lay.contentsMargins().top(),
            ChatWidget._JOINED_SCROLL_TOP_MARGIN,
        )
        self.assertEqual(
            chat.dialog_box_lay.contentsMargins().right(),
            ChatWidget._JOINED_SCROLL_RIGHT_MARGIN,
        )
        self.assertEqual(
            widget.send_box.chats_send_box_lay.contentsMargins().top(), 0
        )
        self.assertEqual(chat.minimumHeight(), 70)
        self.assertEqual(
            widget.send_box.height(), ChatWidget._JOINED_SEND_HEIGHT
        )

    def test_joined_variant_uses_smaller_chat_area(self):
        widget = self._widget(variant=ChatWidget.JOINED)
        chat = self._chat()
        widget.attach_chat(chat)
        widget.resize(400, 230)
        widget.show()
        _APP.processEvents()

        self.assertLess(chat.height(), widget.send_box.height())
        self.assertLess(chat.height(), ChatWidget._SEPARATE_CHAT_MIN_HEIGHT)
        self.assertEqual(chat.minimumHeight(), 70)

    def test_set_variant_switches_spacing_and_properties(self):
        widget = self._widget(variant=ChatWidget.SEPARATE)
        chat = self._chat()
        widget.attach_chat(chat)

        widget.set_variant(ChatWidget.JOINED)
        self.assertEqual(widget.variant, "joined")
        self.assertIs(chat.parentWidget(), widget)
        self.assertTrue(widget.splitter.isHidden())
        self.assertEqual(widget._layout.indexOf(chat), 0)
        self.assertEqual(widget._layout.indexOf(widget.send_box), 1)
        self.assertEqual(chat.main_frame.property("chatVariant"), "joined")
        self.assertEqual(
            widget.send_box.chat_send_input.property("chatVariant"), "joined"
        )
        self.assertEqual(chat.minimumHeight(), 70)
        self.assertEqual(
            widget.send_box.height(), ChatWidget._JOINED_SEND_HEIGHT
        )
        joined_margins = chat.dialog_box_lay.contentsMargins()
        self.assertEqual(
            joined_margins.top(), ChatWidget._JOINED_SCROLL_TOP_MARGIN
        )
        self.assertEqual(
            joined_margins.right(), ChatWidget._JOINED_SCROLL_RIGHT_MARGIN
        )

        widget.set_variant(ChatWidget.SEPARATE)
        self.assertEqual(widget.variant, "separate")
        self.assertIs(chat.parentWidget(), widget.splitter)
        self.assertFalse(widget.splitter.isHidden())
        self.assertEqual(widget._layout.indexOf(widget.splitter), 0)
        self.assertEqual(widget.splitter.indexOf(chat), 0)
        self.assertEqual(chat.main_frame.property("chatVariant"), "separate")
        self.assertEqual(
            widget.send_box.chat_send_input.property("chatVariant"), "separate"
        )
        self.assertEqual(chat.minimumHeight(), 150)
        separate_margins = chat.dialog_box_lay.contentsMargins()
        self.assertEqual(
            (
                separate_margins.left(),
                separate_margins.top(),
                separate_margins.right(),
                separate_margins.bottom(),
            ),
            (0, 0, 0, 0),
        )

    def test_unknown_variant_raises(self):
        widget = self._widget()
        with self.assertRaises(ValueError):
            widget.set_variant("unknown")

    def test_shared_chat_moves_between_widgets(self):
        first = self._widget(variant=ChatWidget.SEPARATE)
        second = self._widget(variant=ChatWidget.JOINED)
        chat = self._chat()

        first.attach_chat(chat)
        second.attach_chat(chat)
        _APP.processEvents()

        self.assertIs(chat.parentWidget(), second)
        self.assertEqual(second._layout.indexOf(chat), 0)
        self.assertEqual(second._layout.indexOf(second.send_box), 1)
        self.assertTrue(second.splitter.isHidden())
        self.assertEqual(first.splitter.indexOf(chat), -1)
        self.assertEqual(first.splitter.count(), 1)
        self.assertEqual(second.splitter.count(), 0)


if __name__ == "__main__":
    unittest.main()
