import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from PySide6.QtWidgets import QApplication

from src.gui.pages.chat_page import ChatPage
from src.gui.pages.gestures_page import GesturesPage
from src.gui.widgets.chat_widget import ChatWidget

_APP = QApplication.instance() or QApplication([])


class ChatPagesTests(unittest.TestCase):
    def setUp(self):
        self._pages = []

    def tearDown(self):
        for page in self._pages:
            page.close()
            page.deleteLater()
        _APP.processEvents()

    def _page(self, page_class):
        page = page_class()
        self._pages.append(page)
        return page

    def test_chat_page_merges_text_and_voice_input(self):
        page = self._page(ChatPage)

        self.assertEqual(page.side_panel_btn.text(), "Чат")
        self.assertEqual(page.side_panel_btn.property("themeIcon"), "text.svg")
        self.assertEqual(page.chat_widget.variant, ChatWidget.SEPARATE)
        self.assertFalse(page.send_box.voice_btn.isHidden())
        self.assertEqual(
            page.send_box.voice_btn.property("themeIcon"), "microphone.svg"
        )

    def test_gesture_page_is_named_gesture_chat(self):
        page = self._page(GesturesPage)

        self.assertEqual(page.side_panel_btn.text(), "Жестовый чат")
        self.assertEqual(page.side_panel_btn.property("themeIcon"), "camera.svg")
        self.assertEqual(page.chat_widget.variant, ChatWidget.JOINED)
        self.assertFalse(hasattr(page.send_box, "voice_btn"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
