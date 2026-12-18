"""Анимированная подсветка кнопок-рекомендаций.

Оптимизации:
- один общий QTimer на все активные подсветки;
- кэширование контура при изменении размера;
- отсутствие QGraphicsDropShadowEffect в кадре: свечение рисуется
  тремя полупрозрачными штрихами по кэшированному пути;
- плавный градиент вдоль контура через QConicalGradient (3 отрисовки
  пути за кадр вместо сотен сегментов);
- анимация только для реально видимых кнопок;
- обновление геометрии по событиям Move/Resize, а не каждый кадр.
"""

from __future__ import annotations

import math
import weakref

from PySide6.QtCore import (
    QElapsedTimer,
    QEvent,
    QPoint,
    QRect,
    QRectF,
    Qt,
    QTimer,
)
from PySide6.QtGui import QBrush, QColor, QConicalGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QPushButton, QWidget

from src.gui.theme_manager import ThemeManager

_GLOW_PADDING = 8
_LINE_MARGIN = 2
_CORNER_RADIUS = 12
_LINE_RATIO = 0.35
_PHASE_STEP = 0.03
_FRAME_MS = 16
_MAX_FRAME_MS = 100


class RunningLineOverlay(QWidget):
    """Прозрачный overlay с бегущей линией по периметру кнопки."""

    def __init__(self, parent, button: QPushButton, theme_name: str = "dark"):
        super().__init__(parent)
        self.button = button
        self.phase = 0.0
        self.theme_name = theme_name
        self._owner_active = False

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self.line_color = QColor("#00FF00")
        self._path = QPainterPath()
        self._path_center = QRectF().center()
        self._cached_size: tuple[int, int] | None = None
        self._last_geometry: QRect | None = None

        self._apply_theme(theme_name)
        self._sync_geometry()
        button.installEventFilter(self)

    def set_theme(self, theme_name: str) -> None:
        self.theme_name = theme_name
        self._apply_theme(theme_name)
        self.update()

    def _apply_theme(self, theme_name: str) -> None:
        colors, _ = ThemeManager.load_theme(theme_name)
        self.line_color = QColor(str(colors.get("glow", "#00FF00")))

    def set_active(self, active: bool) -> None:
        self._owner_active = active

    def _sync_geometry(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        if self.button.parentWidget() is parent:
            rect = self.button.geometry()
        else:
            top_left = self.button.mapTo(parent, QPoint(0, 0))
            rect = QRect(top_left, self.button.size())
        target = rect.adjusted(-_GLOW_PADDING, -_GLOW_PADDING, _GLOW_PADDING, _GLOW_PADDING)
        if target == self._last_geometry:
            return
        self._last_geometry = target
        self.setGeometry(target)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.raise_()

    def eventFilter(self, watched, event) -> bool:
        if watched is self.button:
            event_type = event.type()
            if event_type in (QEvent.Type.Move, QEvent.Type.Resize):
                self._sync_geometry()
            elif event_type == QEvent.Type.Hide:
                self.hide()
            elif event_type == QEvent.Type.Show:
                self._sync_geometry()
                if self._owner_active:
                    self.show()
                    self.raise_()
        return super().eventFilter(watched, event)

    def _ensure_path_cache(self) -> None:
        size = (self.width(), self.height())
        if size == self._cached_size:
            return
        self._cached_size = size

        inset = _GLOW_PADDING + _LINE_MARGIN
        width = max(1.0, self.width() - 2 * inset)
        height = max(1.0, self.height() - 2 * inset)
        rect = QRectF(inset, inset, width, height)
        path = QPainterPath()
        path.addRoundedRect(rect, _CORNER_RADIUS, _CORNER_RADIUS)
        self._path = path
        self._path_center = rect.center()

    def paintEvent(self, event) -> None:
        self._ensure_path_cache()
        if self._path.isEmpty():
            return

        angle = -(self.phase % 4.0) * 90.0
        gradient = QConicalGradient(self._path_center, angle)
        red, green, blue = self.line_color.red(), self.line_color.green(), self.line_color.blue()
        half_width = _LINE_RATIO * 0.5
        for step in range(9):
            position = step / 8.0
            alpha = int(255 * math.sin(position * math.pi))
            gradient.setColorAt(0.5 - half_width + position * 2 * half_width, QColor(red, green, blue, alpha))

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for width, opacity in ((13, 0.14), (8, 0.28), (3, 1.0)):
            pen = QPen(QBrush(gradient), width)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setOpacity(opacity)
            painter.setPen(pen)
            painter.drawPath(self._path)


class _GlowAnimationController:
    """Единый таймер анимации для всех подсветок."""

    def __init__(self) -> None:
        self._timer = QTimer()
        self._timer.setInterval(_FRAME_MS)
        self._timer.timeout.connect(self._tick)
        self._effects: weakref.WeakSet[RecommendationGlowEffect] = weakref.WeakSet()
        self._elapsed = QElapsedTimer()

    def register(self, effect: "RecommendationGlowEffect") -> None:
        self._effects.add(effect)
        if not self._timer.isActive():
            self._elapsed.start()
            self._timer.start()

    def unregister(self, effect: "RecommendationGlowEffect") -> None:
        self._effects.discard(effect)
        if not self._effects:
            self._timer.stop()

    def _tick(self) -> None:
        delta = self._elapsed.restart()
        if delta <= 0:
            delta = _FRAME_MS
        delta = min(delta, _MAX_FRAME_MS)
        for effect in list(self._effects):
            effect._advance(delta)
        if not self._effects:
            self._timer.stop()


_controller: _GlowAnimationController | None = None


def _get_controller() -> _GlowAnimationController:
    global _controller
    if _controller is None:
        _controller = _GlowAnimationController()
    return _controller


class RecommendationGlowEffect:
    """Управляет анимированной подсветкой по периметру кнопки."""

    def __init__(self, button: QPushButton, theme_name: str = "dark"):
        self.button = button
        self.theme_name = theme_name
        self.overlay: RunningLineOverlay | None = None
        self.phase = 0.0
        self.is_active = False
        self._controller: _GlowAnimationController | None = None

    def start(self) -> None:
        if self.is_active:
            if self.overlay is not None:
                self.overlay.set_active(True)
                if self.button.isVisible():
                    self.overlay.raise_()
            return
        self.is_active = True
        if self.overlay is None:
            self._create_overlay()
        self.overlay.set_active(True)
        self.overlay.phase = self.phase
        if self.button.isVisible():
            self.overlay.show()
            self.overlay.raise_()
        self._controller = _get_controller()
        self._controller.register(self)

    def stop(self) -> None:
        self.is_active = False
        if self._controller is not None:
            self._controller.unregister(self)
        if self.overlay is not None:
            self.overlay.set_active(False)
            self.overlay.hide()

    def update_theme(self, theme_name: str) -> None:
        self.theme_name = theme_name
        if self.overlay is not None:
            self.overlay.set_theme(theme_name)

    def _create_overlay(self) -> None:
        self.overlay = RunningLineOverlay(self.button.parentWidget(), self.button, self.theme_name)

    def _advance(self, delta_ms: float) -> None:
        if not self.is_active or self.overlay is None:
            return
        if not self.button.isVisible():
            return
        self.phase += _PHASE_STEP * (delta_ms / _FRAME_MS)
        self.overlay.phase = self.phase
        if self.overlay.isVisible():
            self.overlay.update()
