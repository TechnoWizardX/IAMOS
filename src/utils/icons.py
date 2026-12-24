import importlib
from pathlib import Path

from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QAbstractButton, QApplication, QLabel

ICONS_DIR = Path(__file__).resolve().parents[1] / "resources" / "icons"
_SEMANTIC_ICON_COLORS = {
    "accentButton": {"color": "text_on_accent"},
    "clearHistoryButton": {"color": "text_on_danger"},
    "dangerButton": {"color": "text_on_danger"},
    "checkableButton": {"checked": "text_on_accent"},
    "sidePanelButton": {"checked": "nav_checked_text"},
}


class ThemeIcons:
    _colors: dict[str, QColor] = {"text_1": QColor("#000000")}
    _cache: dict[tuple[str, str, str], QIcon] = {}

    @classmethod
    def _parse_color(cls, color: str) -> QColor:
        parsed = QColor(color)
        if not parsed.isValid():
            raise ValueError(f"Invalid theme icon color: {color!r}")
        return parsed

    @classmethod
    def set_theme_palette(cls, colors: dict[str, str]) -> None:
        parsed = {
            key: cls._parse_color(str(value))
            for key, value in colors.items()
        }
        if "text_1" not in parsed:
            parsed["text_1"] = cls._colors["text_1"]
        if parsed != cls._colors:
            cls._colors = parsed
            cls._cache.clear()
        cls.refresh()

    @classmethod
    def set_theme_color(cls, color: str) -> None:
        new_color = cls._parse_color(color)
        if new_color != cls._colors.get("text_1"):
            cls._colors["text_1"] = new_color
            cls._cache.clear()
        cls.refresh()

    @classmethod
    def _color_for(cls, color_key: str) -> QColor:
        return cls._colors.get(color_key) or cls._colors["text_1"]

    @classmethod
    def _source_icon(cls, filename: str) -> QIcon:
        try:
            resources = importlib.import_module("src.resources.resources")
        except ModuleNotFoundError as error:
            if error.name != "src.resources.resources":
                raise
            resources = None

        resource_icon = QIcon(f":/icons/{filename}")
        if not resource_icon.isNull():
            return resource_icon

        icon_paths = getattr(resources, "ICON_PATHS", {}) if resources else {}
        path = Path(icon_paths.get(filename, ICONS_DIR / filename))
        if not path.is_file():
            raise FileNotFoundError(f"Icon not found: {path}")
        return QIcon(str(path))

    @classmethod
    def _recolor(cls, pixmap: QPixmap, color: QColor) -> QPixmap:
        result = pixmap.copy()
        painter = QPainter(result)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(result.rect(), color)
        painter.end()
        return result

    @classmethod
    def _render_icon(cls, filename: str, color: QColor) -> QIcon:
        source = cls._source_icon(filename).pixmap(QSize(64, 64))
        if source.isNull():
            raise ValueError(f"Unable to load icon: {filename}")
        return QIcon(cls._recolor(source, color))

    @classmethod
    def icon(
        cls,
        filename: str,
        color_key: str = "text_1",
        checked_color_key: str | None = None,
    ) -> QIcon:
        off_color = cls._color_for(color_key)
        if not checked_color_key:
            cache_key = (filename, off_color.name(), "")
            if cache_key not in cls._cache:
                cls._cache[cache_key] = cls._render_icon(filename, off_color)
            return cls._cache[cache_key]

        on_color = cls._color_for(checked_color_key)
        cache_key = (filename, off_color.name(), on_color.name())
        if cache_key not in cls._cache:
            off_icon = cls._render_icon(filename, off_color)
            on_icon = cls._render_icon(filename, on_color)
            icon = QIcon()
            for mode in (QIcon.Mode.Normal, QIcon.Mode.Active):
                icon.addPixmap(
                    off_icon.pixmap(QSize(64, 64), mode),
                    mode,
                    QIcon.State.Off,
                )
                icon.addPixmap(
                    on_icon.pixmap(QSize(64, 64), mode),
                    mode,
                    QIcon.State.On,
                )
            cls._cache[cache_key] = icon
        return cls._cache[cache_key]

    @classmethod
    def pixmap(
        cls, filename: str, size: QSize, color_key: str = "text_1"
    ) -> QPixmap:
        source = cls._source_icon(filename).pixmap(size)
        if source.isNull():
            raise ValueError(f"Unable to load icon: {filename}")
        return cls._recolor(source, cls._color_for(color_key))

    @classmethod
    def refresh(cls) -> None:
        app = QApplication.instance()
        if app is None:
            return
        for widget in app.allWidgets():
            filename = widget.property("themeIcon")
            if filename and isinstance(widget, QAbstractButton):
                color_key = widget.property("themeIconColor") or "text_1"
                checked_key = widget.property("themeIconCheckedColor") or None
                widget.setIcon(
                    cls.icon(str(filename), str(color_key), checked_key)
                )
            filename = widget.property("themePixmap")
            if filename and isinstance(widget, QLabel):
                color_key = widget.property("themePixmapColor") or "text_1"
                widget.setPixmap(
                    cls.pixmap(str(filename), widget.size(), str(color_key))
                )


def set_theme_icon(
    widget: QAbstractButton,
    filename: str,
    color: str | None = None,
    checked_color: str | None = None,
) -> None:
    semantic = _SEMANTIC_ICON_COLORS.get(widget.objectName(), {})
    if color is None:
        color = semantic.get("color", "text_1")
    if checked_color is None:
        checked_color = semantic.get("checked")
    widget.setProperty("themeIcon", filename)
    widget.setProperty("themeIconColor", color)
    widget.setProperty("themeIconCheckedColor", checked_color or "")
    widget.setIcon(ThemeIcons.icon(filename, color, checked_color))


def set_theme_pixmap(
    widget: QLabel, filename: str, color: str = "text_1"
) -> None:
    widget.setProperty("themePixmap", filename)
    widget.setProperty("themePixmapColor", color)
    widget.setPixmap(ThemeIcons.pixmap(filename, widget.size(), color))
