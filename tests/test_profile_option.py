import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from src.gui.widgets.options import ProfileOption

_APP = QApplication.instance() or QApplication([])


class ProfileOptionTests(unittest.TestCase):
    def test_edit_mode_preserves_row_width(self):
        host = QWidget()
        layout = QVBoxLayout(host)
        option = ProfileOption(
            "ФИО",
            "Иванов Иван Иванович",
            True,
            "Users",
            ["surname", "firstname", "patronymic"],
            True,
        )
        layout.addWidget(
            option, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
        )
        host.resize(600, 200)
        host.show()
        QTest.qWait(50)

        width_before = option.width()
        option._start_editing()
        QTest.qWait(50)

        self.assertTrue(option.value_edit.isVisible())
        self.assertEqual(option.width(), width_before)
        self.assertGreaterEqual(
            option.value_edit.width(), option.value_label.sizeHint().width()
        )

        host.close()
        host.deleteLater()
        _APP.processEvents()


if __name__ == "__main__":
    unittest.main(verbosity=2)
