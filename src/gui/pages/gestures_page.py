# src/gui/pages/gestures_page.py

import threading

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton,
                             QSizePolicy, QSplitter, QStackedLayout,
                             QVBoxLayout, QWidget)

from src.gui.pages.base_input_page import BaseInputPage
from src.gui.widgets.chat_widget import ChatWidget
from src.utils.config_manager import get_settings_config_value
from src.utils.icons import set_theme_icon
from src.utils.logger import logger

_GESTURE_IMPORT_LOCK = threading.Lock()
_gesture_camera_thread = None


def _import_gesture_camera_thread():
    """Импортирует mediapipe-модуль жестов один раз, при первом обращении.

    Импорт занимает ~10 секунд и ~290 МБ RSS, поэтому выполняется только
    когда пользователь открыл страницу жестов или включил камеру.
    """
    global _gesture_camera_thread
    with _GESTURE_IMPORT_LOCK:
        if _gesture_camera_thread is None:
            from src.modules.gesture.gestures import GestureCameraThread

            _gesture_camera_thread = GestureCameraThread
    return _gesture_camera_thread


class GesturesPage(BaseInputPage):
    """
    Страница жестового ввода: чат, поле ввода и превью камеры с распознаванием жестов.
    """

    _gesture_module_loaded = Signal(bool)
    CHAT_VARIANT = ChatWidget.JOINED
    _DEFAULT_CAMERA_ASPECT_RATIO = 16 / 9

    def __init__(self):
        super().__init__()
        self.side_panel_btn.setText("Жестовый ввод")
        set_theme_icon(self.side_panel_btn, "camera.svg")

        self.camera_thread = None
        self._gesture_processing = False
        self._last_gesture_text = ""
        self._last_status_text = ""
        self._chat_sizes = []
        self._gesture_loading = False
        self._gesture_ready = False
        self._camera_running = False
        self._camera_aspect_ratio = self._DEFAULT_CAMERA_ASPECT_RATIO
        self._gesture_module_loaded.connect(self._on_gesture_module_loaded)
        self._sync_camera_button()

    def showEvent(self, event):
        super().showEvent(event)
        self._update_camera_max_height()
        self._preload_gesture_module()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_camera_max_height()

    def _preload_gesture_module(self):
        """Готовит mediapipe в фоне, чтобы «Старт» не подвешивал интерфейс."""
        if self._gesture_ready or self._gesture_loading:
            return

        self._gesture_loading = True
        self._sync_camera_button()
        self.camera_preview_label.setText("Подготовка модуля жестов…")
        self._set_status_text("Подготовка модуля жестов…")

        def load_module():
            try:
                _import_gesture_camera_thread()
                success = True
            except Exception as error:
                logger(
                    "GesturesPage",
                    "ERROR",
                    f"Не удалось загрузить модуль распознавания жестов: {error}",
                )
                success = False
            try:
                self._gesture_module_loaded.emit(success)
            except RuntimeError:
                # Страница могла быть удалена, пока шёл импорт.
                pass

        threading.Thread(
            target=load_module, name="gesture-import", daemon=True
        ).start()

    def _on_gesture_module_loaded(self, success: bool):
        self._gesture_loading = False
        self._gesture_ready = success
        self._sync_camera_button()
        if success:
            self.camera_preview_label.setText("Нажмите «Старт» для запуска")
            self._set_status_text(self._idle_status_text())
        else:
            self.camera_preview_label.setText(
                "Модуль распознавания жестов недоступен"
            )
            self._set_status_text("Модуль распознавания жестов недоступен")

    @staticmethod
    def _idle_status_text() -> str:
        return "Нажмите «Старт» — здесь появятся подсказки и распознанные действия"

    def _set_status_text(self, text: str):
        self._last_status_text = text
        self.status_label.setText(text)

    def _setup_layout(self):
        """Сверху большой блок камеры с плашкой действий, снизу чат."""
        main_lay = QVBoxLayout(self)
        main_lay.setContentsMargins(0, 0, 0, 0)
        main_lay.setSpacing(0)

        self.chat_splitter = QSplitter(Qt.Orientation.Vertical, self)
        self.chat_splitter.setObjectName("cameraSplitter")
        self.chat_splitter.setHandleWidth(4)
        self.chat_splitter.setChildrenCollapsible(False)

        self.camera_frame = QFrame(self.chat_splitter)
        self.camera_frame.setObjectName("gesturesCameraFrame")
        self.camera_frame.setMinimumHeight(300)

        self.camera_lay = QStackedLayout(self.camera_frame)
        self.camera_lay.setContentsMargins(0, 0, 0, 0)
        self.camera_lay.setStackingMode(QStackedLayout.StackingMode.StackAll)

        self.camera_preview_label = QLabel("Нажмите «Старт» для запуска", self.camera_frame)
        self.camera_preview_label.setObjectName("cameraPreviewLabel")
        self.camera_preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.camera_preview_label.setMinimumSize(420, 260)
        self.camera_preview_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.camera_preview_label.setScaledContents(False)
        self.camera_lay.addWidget(self.camera_preview_label)

        self.camera_overlay = QWidget(self.camera_frame)
        self.camera_overlay.setObjectName("gestureCameraOverlay")
        overlay_lay = QVBoxLayout(self.camera_overlay)
        overlay_lay.setContentsMargins(10, 10, 10, 10)
        overlay_lay.setSpacing(8)
        overlay_lay.addStretch(1)

        self.status_frame = QFrame(self.camera_overlay)
        self.status_frame.setObjectName("gestureStatusPlaque")
        status_lay = QHBoxLayout(self.status_frame)
        status_lay.setContentsMargins(14, 8, 14, 8)

        self.status_label = QLabel(self._idle_status_text(), self.status_frame)
        self.status_label.setObjectName("gestureStatusLabel")
        self.status_label.setWordWrap(True)
        self.status_label.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.status_label.setMinimumHeight(40)
        status_lay.addWidget(self.status_label, 1)
        overlay_lay.addWidget(self.status_frame)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)

        self.camera_btn = QPushButton("Старт", self.camera_overlay)
        self.camera_btn.setObjectName("accentButton")
        self.camera_btn.setToolTip("Запустить камеру")
        self.camera_btn.clicked.connect(self.toggle_camera)

        btn_layout.addWidget(self.camera_btn)
        btn_layout.addStretch(1)
        overlay_lay.addLayout(btn_layout)

        self.camera_lay.addWidget(self.camera_overlay)
        self.camera_lay.setCurrentWidget(self.camera_overlay)
        self.camera_overlay.raise_()

        self.chat_widget.setParent(self.chat_splitter)
        self.chat_widget.setMinimumHeight(320)

        self.chat_splitter.addWidget(self.camera_frame)
        self.chat_splitter.addWidget(self.chat_widget)
        self.chat_splitter.setSizes([560, 230])
        self.chat_splitter.setStretchFactor(0, 1)
        self.chat_splitter.setStretchFactor(1, 0)

        main_lay.addWidget(self.chat_splitter)

    def attach_chat(self, dialog_box):
        already_attached = (
            self.dialog_box is dialog_box
            and dialog_box.parentWidget() is self.chat_widget.splitter
        )
        super().attach_chat(dialog_box)
        if already_attached:
            return
        if len(self._chat_sizes) == self.chat_splitter.count():
            self.chat_splitter.setSizes(self._chat_sizes)
        else:
            total = sum(self.chat_splitter.sizes())
            if total < 300:
                self.chat_splitter.setSizes([560, 230])
            else:
                camera_share = max(300, int(total * 0.71))
                self.chat_splitter.setSizes([camera_share, total - camera_share])

    def hideEvent(self, event):
        if self.dialog_box is not None and hasattr(self, "chat_splitter"):
            self._chat_sizes = self.chat_splitter.sizes()
        super().hideEvent(event)

    # ---------- Управление камерой ----------

    def _sync_camera_button(self):
        if not hasattr(self, "camera_btn"):
            return
        running = self._camera_running
        self.camera_btn.setText("Стоп" if running else "Старт")
        self.camera_btn.setObjectName(
            "dangerButton" if running else "accentButton"
        )
        self.camera_btn.setToolTip(
            "Остановить камеру" if running else "Запустить камеру"
        )
        self.camera_btn.setEnabled(
            running or (self._gesture_ready and not self._gesture_loading)
        )
        style = self.camera_btn.style()
        if style is not None:
            style.unpolish(self.camera_btn)
            style.polish(self.camera_btn)
        self.camera_btn.update()

    def toggle_camera(self):
        if self._camera_running:
            self.stop_camera()
        else:
            self.start_camera()

    def _update_camera_max_height(self):
        camera_frame = getattr(self, "camera_frame", None)
        if camera_frame is None:
            return
        width = camera_frame.width()
        if width <= 0 or self._camera_aspect_ratio <= 0:
            return
        target_height = max(
            camera_frame.minimumHeight(),
            int(round(width / self._camera_aspect_ratio)),
        )
        if camera_frame.maximumHeight() != target_height:
            camera_frame.setMaximumHeight(target_height)

    def start_camera(self):
        if self.camera_thread is not None:
            if self.camera_thread.isRunning():
                return
            # Поток уже завершился (например, из-за ошибки) — убираем старый
            self.stop_camera()

        if not self._gesture_ready:
            # Импорт mediapipe ещё идёт в фоне — не блокируем интерфейс.
            self._preload_gesture_module()
            return

        self.send_box.reset_gesture_state()
        self.camera_preview_label.clear()
        self.camera_preview_label.setText("Запуск камеры…")
        self._set_status_text("Запуск камеры…")

        camera_index = get_settings_config_value("camera_index")
        self.camera_thread = _import_gesture_camera_thread()(
            camera_index=camera_index
        )
        self.camera_thread.frame_ready.connect(self.on_frame_ready)
        self.camera_thread.status_ready.connect(self.on_status_ready)
        self.camera_thread.command_ready.connect(
            lambda cmd: self.send_box.gesture_text_ready.emit(cmd)
        )
        self.camera_thread.finished.connect(self._on_camera_thread_finished)
        self.camera_thread.start()

        self._camera_running = True
        self._sync_camera_button()

    def stop_camera(self):
        thread = self.camera_thread
        self.camera_thread = None
        if thread is not None:
            if thread.isRunning():
                for signal in (
                    thread.frame_ready,
                    thread.status_ready,
                    thread.command_ready,
                    thread.finished,
                ):
                    try:
                        signal.disconnect()
                    except (RuntimeError, TypeError):
                        pass
            thread.stop()

        self._camera_running = False
        self._sync_camera_button()
        self.camera_preview_label.clear()
        self.camera_preview_label.setText("Нажмите «Старт» для запуска")
        self._set_status_text(self._idle_status_text())

    def _on_camera_thread_finished(self):
        if self.sender() is not self.camera_thread:
            return
        self.camera_thread = None
        self._camera_running = False
        self._sync_camera_button()

    def on_frame_ready(self, q_image: QImage):
        """Отображает кадр с камеры со скруглёнными углами."""
        if self.camera_thread is None or q_image.isNull():
            return
        if q_image.width() > 0 and q_image.height() > 0:
            self._camera_aspect_ratio = q_image.width() / q_image.height()
        self._update_camera_max_height()
        label_size = self.camera_preview_label.size()
        scaled = q_image.scaled(
            label_size.width(), label_size.height(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        rounded = self._rounded_image(scaled, radius=12)
        self.camera_preview_label.setPixmap(QPixmap.fromImage(rounded))

    def on_status_ready(self, status: str):
        if status == self._last_status_text:
            return
        if "Ошибка" in status:
            self._set_status_text(status)
            self.camera_preview_label.setPixmap(QPixmap())
            self.camera_preview_label.setText(
                "Ошибка камеры — подробности в плашке статуса"
            )
            logger("GesturesPage", "ERROR", f"Статус жестов: {status}")
            return
        if self.camera_thread is None:
            return
        self._set_status_text(status)

    @staticmethod
    def _rounded_image(image: QImage, radius: int = 12) -> QImage:
        result = QImage(image.size(), QImage.Format.Format_ARGB32)
        result.fill(Qt.GlobalColor.transparent)
        painter = QPainter(result)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, image.width(), image.height(), radius, radius)
        painter.setClipPath(path)
        painter.drawImage(0, 0, image)
        painter.end()
        return result
