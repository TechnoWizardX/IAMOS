from PySide6.QtCore import QEvent, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QLabel,
                             QSizePolicy, QWidget)

from src.gui.signals import ui_signals
from src.gui.theme_manager import ThemeManager
from src.utils.config_manager import (load_settings_config,
                                      set_settings_config_value)


class _WrappingLabel(QLabel):
    """QLabel, ??????? ????? ????????? ?? ?????? ? ?????????? ?????."""

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        return QSize(0, hint.height())

    def minimumSizeHint(self) -> QSize:
        hint = super().minimumSizeHint()
        return QSize(0, hint.height())


class ToggleSwitch(QAbstractButton):
    """????????? ????????????? ? ??????? ????????? ? ???????????? ???????????."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("toggleSwitch")
        self.setCheckable(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(52, 30)
        self.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed
        )

        self._anim_progress = 0.0
        self._anim_target = 0.0
        self._apply_theme()
        ui_signals.settings_changed.connect(self._on_settings_changed)

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)  # ~60 FPS
        self._anim_timer.timeout.connect(self._animate)
        self.toggled.connect(self._on_toggled)

    def sizeHint(self) -> QSize:
        return QSize(52, 30)

    def minimumSizeHint(self) -> QSize:
        return QSize(52, 30)

    def _on_toggled(self, checked: bool):
        self._anim_target = 1.0 if checked else 0.0
        if not self._anim_timer.isActive():
            self._anim_timer.start()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
            event.accept()
            return
        super().keyPressEvent(event)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.update()

    def _animate(self):
        """??????? ???????? ????????????"""
        diff = self._anim_target - self._anim_progress
        if abs(diff) < 0.01:
            self._anim_progress = self._anim_target
            self._anim_timer.stop()
        else:
            self._anim_progress += diff * 0.3
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        width = self.width()
        height = self.height()

        # ??? - ??????????? ?????????????
        bg_rect = QRectF(1, height/2 - 11, width - 2, 22)
        path = QPainterPath()
        path.addRoundedRect(bg_rect, 11, 11)

        # ???? ???? ? ?????????
        bg_color = self._bg_color_on if self.isChecked() else self._bg_color_off
        painter.fillPath(path, bg_color)

        # ???? ? ????????? ???????
        circle_radius = 9
        max_x = width - circle_radius - 2
        min_x = circle_radius + 2
        circle_x = min_x + (max_x - min_x) * self._anim_progress
        circle_y = height / 2

        painter.setBrush(self._circle_color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(circle_x - circle_radius, circle_y - circle_radius,
                                   circle_radius * 2, circle_radius * 2))

        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(self._focus_color, 2))
            painter.drawRoundedRect(
                QRectF(1, 1, width - 2, height - 2), 10, 10
            )
        painter.end()

    def _on_settings_changed(self, changes: dict):
        if "theme" in changes:
            self._apply_theme()

    def _apply_theme(self):
        """????????? ????? ?????????????."""
        self._bg_color_off = QColor(str(ThemeManager.get_color("toggle_off")))
        self._bg_color_on = QColor(str(ThemeManager.get_color("toggle_on")))
        self._circle_color = QColor(str(ThemeManager.get_color("toggle_circle")))
        self._focus_color = QColor(str(ThemeManager.get_color("glow")))
        self.update()


class ToggleSwitchRow(QWidget):
    """Фрейм с меткой и переключателем для настроек"""

    toggled = Signal(bool)

    def __init__(self, text, parent=None, checked=False):
        super().__init__(parent)
        self.setObjectName("toggleSwitchRow")

        # Основной лайаут
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # фрейм для переключателя
        self.toggle_frame = QFrame()
        self.toggle_frame.setObjectName("toggleSwitchFrame")
        self.toggle_frame.setMinimumHeight(40)
        self.toggle_frame.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        main_layout.addWidget(self.toggle_frame)

        # лайаут фрейма переключателя
        self.toggle_frame_lay = QHBoxLayout(self.toggle_frame)
        self.toggle_frame_lay.setContentsMargins(10, 5, 15, 10)
        self.toggle_frame_lay.setSpacing(10)

        # Текстовая метка
        self.label = _WrappingLabel(text)
        self.label.setObjectName("toggleSwitchRowLabel")
        self.label.setWordWrap(True)
        self.label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        self.label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.label.installEventFilter(self)
        self.toggle_frame_lay.addWidget(self.label, 1)

        # Переключатель
        self.toggle_switch = ToggleSwitch()
        self.toggle_switch.setAccessibleName(text)
        self.toggle_frame_lay.addWidget(
            self.toggle_switch, 0, Qt.AlignmentFlag.AlignVCenter
        )
        self.label.setBuddy(self.toggle_switch)

        # Подключаем сигнал
        self.toggle_switch.toggled.connect(self.toggled.emit)

    def eventFilter(self, obj, event):
        if (
            obj is self.label
            and event.type() == QEvent.Type.MouseButtonRelease
            and event.button() == Qt.MouseButton.LeftButton
        ):
            self.toggle_switch.toggle()
            event.accept()
            return True
        return super().eventFilter(obj, event)

    def isChecked(self):
        return self.toggle_switch.isChecked()

    def setChecked(self, state):
        self.toggle_switch.setChecked(state)

class ToggleSwitchState:
    """Класс для сохранения и загрузки состояния переключателя"""
    
    def __init__(self, config_key):
        self.config_key = config_key
    
    def save(self, state):
        """Сохраняет состояние переключателя в конфиг"""
        set_settings_config_value(self.config_key, state)
        ui_signals.settings_changed.emit({self.config_key: state})
    
    def load(self):
        """Загружает состояние переключателя из конфига"""
        settings_config = load_settings_config()
        return settings_config.get(self.config_key, False)