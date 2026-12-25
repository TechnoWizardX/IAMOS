from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class _RoleLabel(QLabel):
    def minimumSizeHint(self) -> QSize:
        hint = super().minimumSizeHint()
        return QSize(0, hint.height())


class ThemeColorSwatch(QWidget):
    def __init__(self, color: str, border_color: str, parent=None):
        super().__init__(parent)
        self._color = QColor(color)
        self._border_color = QColor(border_color)
        self.setFixedSize(25, 18)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        outer = self.rect().adjusted(1, 1, -1, -1)
        inner = outer.adjusted(1, 1, -1, -1)
        painter.setBrush(self._border_color)
        painter.drawRoundedRect(outer, 4, 4)
        painter.setBrush(self._color)
        painter.drawRoundedRect(inner, 3, 3)


class ThemeCard(QPushButton):
    def __init__(
        self,
        title: str,
        theme_key: str,
        color_roles: list[tuple[str, str]],
        border_color: str,
        parent=None,
    ):
        super().__init__(parent)
        self.theme_key = theme_key
        self.setObjectName("themeCard")
        self.setCheckable(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(f"Тема {title}")
        self.setMinimumHeight(92)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)

        title_label = QLabel(title)
        title_label.setObjectName("themeCardTitle")
        title_label.setWordWrap(True)
        title_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(title_label)

        palette = QHBoxLayout()
        palette.setContentsMargins(0, 0, 0, 0)
        palette.setSpacing(10)
        descriptions = []
        for role, color_value in color_roles:
            swatch_group = QVBoxLayout()
            swatch_group.setContentsMargins(0, 0, 0, 0)
            swatch_group.setSpacing(4)

            swatch = ThemeColorSwatch(color_value, border_color)
            swatch.setToolTip(f"{role}: {color_value}")
            swatch_group.addWidget(swatch, 0, Qt.AlignmentFlag.AlignHCenter)

            role_label = _RoleLabel(role)
            role_label.setObjectName("themeCardColorLabel")
            role_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            role_label.setAttribute(
                Qt.WidgetAttribute.WA_TransparentForMouseEvents
            )
            swatch_group.addWidget(role_label)
            palette.addLayout(swatch_group)
            descriptions.append(f"{role}: {color_value}")

        palette.addStretch(1)
        layout.addLayout(palette)
        self.setAccessibleDescription("; ".join(descriptions))
