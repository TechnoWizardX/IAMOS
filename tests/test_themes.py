"""Проверки единого шаблона QSS и JSON-палитр тем.

Запуск без внешних зависимостей:
    python tests/test_themes.py
"""

import json
import os
import re
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage, QRegion
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QStyle, QStyleOptionSlider, QWidget

from src.gui.theme_manager import (
    BASE_STYLESHEET_PATH,
    THEME_NAMES,
    THEMES_DIR,
    ThemeManager,
)
from src.gui.widgets.theme_card import ThemeCard, ThemeColorSwatch


def _theme_colors(name: str) -> dict:
    path = THEMES_DIR / f"{name}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise AssertionError(f"Theme palette must be a JSON object: {path}")
    return data


class ThemeManagerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        ThemeManager.clear_cache()

    def test_base_stylesheet_exists(self):
        self.assertTrue(BASE_STYLESHEET_PATH.is_file())
        self.assertTrue(BASE_STYLESHEET_PATH.read_text(encoding="utf-8").strip())

    def test_no_per_theme_stylesheets(self):
        self.assertEqual(list(THEMES_DIR.glob("*.qss")), [])

    def test_all_themes_load_without_placeholders(self):
        for name in THEME_NAMES:
            colors, stylesheet = ThemeManager.load_theme(name)
            self.assertIsInstance(colors, dict)
            self.assertTrue(stylesheet.strip())
            self.assertNotIn("{{", stylesheet)
            self.assertNotIn("}}", stylesheet)

    def test_all_palettes_have_same_keys(self):
        key_sets = {name: set(_theme_colors(name)) for name in THEME_NAMES}
        reference = key_sets[THEME_NAMES[0]]
        for name, keys in key_sets.items():
            self.assertEqual(keys, reference, name)

    def test_template_placeholders_exist_in_every_palette(self):
        template = BASE_STYLESHEET_PATH.read_text(encoding="utf-8")
        placeholders = set(re.findall(r"\{\{(\w+)\}\}", template))
        self.assertTrue(placeholders)

        for name in THEME_NAMES:
            colors = _theme_colors(name)
            self.assertLessEqual(placeholders, set(colors), name)
            for key in placeholders:
                self.assertNotIsInstance(
                    colors[key], (dict, list), f"{name}.{key}"
                )

    def test_unknown_theme_falls_back_to_light(self):
        colors, stylesheet = ThemeManager.load_theme("does-not-exist")
        self.assertEqual(colors, _theme_colors("light"))
        self.assertEqual(stylesheet, ThemeManager.load_theme("light")[1])

    def test_apply_all_themes(self):
        for name in THEME_NAMES:
            ThemeManager.apply_theme(name)
            self.assertEqual(ThemeManager.current_theme, name)
            self.assertTrue(QApplication.instance().styleSheet())

    def test_chat_scrollbar_is_inset_for_rounded_corners(self):
        from unittest.mock import patch

        from src.gui.widgets import chat_dialog

        self.app.setStyleSheet(ThemeManager.load_theme("gruvbox")[1])
        with patch.object(chat_dialog, "load_chat_history_page", return_value=[]):
            dialog = chat_dialog.DialogBox()
            dialog.resize(200, 200)
            dialog.show()
            self.addCleanup(dialog.deleteLater)
            QTest.qWait(20)
            bar = dialog.scroll_area.verticalScrollBar()
            bar.setRange(0, 1000)
            bar.setPageStep(100)
            QTest.qWait(20)

            option = QStyleOptionSlider()
            bar.initStyleOption(option)
            groove = bar.style().subControlRect(
                QStyle.ComplexControl.CC_ScrollBar,
                option,
                QStyle.SubControl.SC_ScrollBarGroove,
                bar,
            )

        self.assertEqual(groove.width(), 8)
        self.assertGreaterEqual(groove.left(), 0)
        self.assertGreaterEqual(groove.top(), 8)
        self.assertGreaterEqual(
            bar.height() - (groove.top() + groove.height()), 8
        )
        self.assertGreaterEqual(
            bar.width() - (groove.left() + groove.width()), 4
        )

    def test_theme_card_shows_palette_and_is_selectable(self):
        colors, stylesheet = ThemeManager.load_theme("nord")
        self.app.setStyleSheet(stylesheet)
        card = ThemeCard(
            "Nord",
            "nord",
            [
                ("Фон", colors["bg_1"]),
                ("Панель", colors["bg_2"]),
                ("Акцент", colors["accent_1"]),
                ("Текст", colors["text_1"]),
            ],
            colors["border_1"],
        )
        self.addCleanup(card.deleteLater)
        card.show()
        QTest.mouseClick(card, Qt.MouseButton.LeftButton)

        self.assertTrue(card.isCheckable())
        self.assertTrue(card.isChecked())
        self.assertEqual(len(card.findChildren(ThemeColorSwatch)), 4)
        self.assertIn(colors["accent_1"], card.accessibleDescription())

    def test_theme_swatch_border_is_visible_on_all_sides_at_fractional_dpi(self):
        dpr = 1.25
        swatch = ThemeColorSwatch("#FFFFFF", "#5B6370")
        image = QImage(
            round(swatch.width() * dpr),
            round(swatch.height() * dpr),
            QImage.Format.Format_ARGB32,
        )
        image.setDevicePixelRatio(dpr)
        image.fill(QColor("#DFE3E8"))
        swatch.render(
            image,
            QPoint(),
            QRegion(),
            QWidget.RenderFlag.DrawChildren,
        )

        mid_row = image.height() // 2
        mid_col = image.width() // 2
        left = min(image.pixelColor(x, mid_row).green() for x in range(2))
        right = min(
            image.pixelColor(x, mid_row).green()
            for x in range(image.width() - 2, image.width())
        )
        top = min(image.pixelColor(mid_col, y).green() for y in range(2))
        bottom = min(
            image.pixelColor(mid_col, y).green()
            for y in range(image.height() - 2, image.height())
        )

        for side in (left, right, top, bottom):
            self.assertLess(side, 170)


if __name__ == "__main__":
    unittest.main(verbosity=2)
