# src/gui/pages/gestures_page.py

import threading

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton,
                             QSizePolicy, QSplitter, QVBoxLayout, QWidget)

from src.gui.pages.base_input_page import BaseInputPage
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

    def __init__(self):
        super().__init__()
        self.side_panel_btn.setText("Жестовый ввод")
        set_theme_icon(self.side_panel_btn, "camera.svg")

        self.camera_thread = None
        self._gesture_processing = False
        self._last_gesture_text = ""
        self._last_status_text = ""
        self._gesture_loading = False
        self._gesture_ready = False
        self._gesture_module_loaded.connect(self._on_gesture_module_loaded)

        self._rebuild_layout()

    def showEvent(self, event):
        super().showEvent(event)
        self._preload_gesture_module()

    def _preload_gesture_module(self):
        """Готовит mediapipe в фоне, чтобы «Старт» не подвешивал интерфейс."""
        if self._gesture_ready or self._gesture_loading:
            return

        self._gesture_loading = True
        self.start_btn.setEnabled(False)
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
        self.start_btn.setEnabled(True)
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

    def _rebuild_layout(self):
        """
        Перестраивает layout: сверху большой блок камеры с плашкой действий,
        снизу — чат и поле ввода. Чат подключается через attach_chat.
        """
        self.send_box.setParent(None)

        old_layout = self.layout()
        if old_layout is not None:
            while old_layout.count():
                item = old_layout.takeAt(0)
                w = item.widget()
                if w is not None:
                    w.setParent(None)
            QWidget().setLayout(old_layout)

        main_lay = QVBoxLayout(self)
        main_lay.setContentsMargins(0, 0, 0, 0)
        main_lay.setSpacing(0)

        self.chat_splitter = QSplitter(Qt.Orientation.Vertical, self)
        self.chat_splitter.setObjectName("cameraSplitter")
        self.chat_splitter.setHandleWidth(10)
        self.chat_splitter.setChildrenCollapsible(False)

        self.camera_frame = QFrame(self.chat_splitter)
        self.camera_frame.setObjectName("gesturesCameraFrame")
        self.camera_frame.setMinimumHeight(300)

        camera_lay = QVBoxLayout(self.camera_frame)
        camera_lay.setContentsMargins(10, 10, 10, 10)
        camera_lay.setSpacing(8)

        self.camera_preview_label = QLabel("Нажмите «Старт» для запуска", self.camera_frame)
        self.camera_preview_label.setObjectName("cameraPreviewLabel")
        self.camera_preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.camera_preview_label.setMinimumSize(420, 260)
        self.camera_preview_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.camera_preview_label.setScaledContents(False)
        camera_lay.addWidget(self.camera_preview_label, stretch=1)

        self.status_frame = QFrame(self.camera_frame)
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
        camera_lay.addWidget(self.status_frame)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)

        self.start_btn = QPushButton("Старт", self.camera_frame)
        self.start_btn.setObjectName("accentButton")
        self.start_btn.clicked.connect(self.start_camera)

        self.stop_btn = QPushButton("Стоп", self.camera_frame)
        self.stop_btn.setObjectName("dangerButton")
        self.stop_btn.clicked.connect(self.stop_camera)
        self.stop_btn.setEnabled(False)

        btn_layout.addWidget(self.start_btn)
        btn_layout.addWidget(self.stop_btn)
        btn_layout.addStretch(1)
        camera_lay.addLayout(btn_layout)

        self.chat_panel = QWidget(self.chat_splitter)
        self.chat_panel.setMinimumHeight(190)
        self._chat_panel_lay = QVBoxLayout(self.chat_panel)
        self._chat_panel_lay.setContentsMargins(0, 0, 0, 0)
        self._chat_panel_lay.setSpacing(8)

        self._chat_placeholder = QWidget(self.chat_panel)
        self._chat_placeholder.setMinimumHeight(120)
        self._chat_panel_lay.addWidget(self._chat_placeholder, 1)

        self.send_box.setParent(self.chat_panel)
        self._chat_panel_lay.addWidget(self.send_box)

        self.chat_splitter.addWidget(self.camera_frame)
        self.chat_splitter.addWidget(self.chat_panel)
        self.chat_splitter.setSizes([540, 260])
        self.chat_splitter.setStretchFactor(0, 1)
        self.chat_splitter.setStretchFactor(1, 0)

        main_lay.addWidget(self.chat_splitter)

    def attach_chat(self, dialog_box):
        if self.dialog_box is dialog_box and dialog_box.parentWidget() is self.chat_panel:
            return
        self.dialog_box = dialog_box
        dialog_box.setParent(None)

        if self._chat_placeholder is not None:
            self._chat_placeholder.setParent(None)
            self._chat_placeholder.deleteLater()
            self._chat_placeholder = None

        self._chat_panel_lay.insertWidget(0, dialog_box, 1)
        if len(self._chat_sizes) == self.chat_splitter.count():
            self.chat_splitter.setSizes(self._chat_sizes)
        else:
            total = max(1, sum(self.chat_splitter.sizes()))
            camera_share = max(280, int(total * 0.66))
            self.chat_splitter.setSizes([camera_share, total - camera_share])
        dialog_box.show()

    # ---------- Управление камерой ----------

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

        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)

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

        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.camera_preview_label.clear()
        self.camera_preview_label.setText("Нажмите «Старт» для запуска")
        self._set_status_text(self._idle_status_text())

    def _on_camera_thread_finished(self):
        if self.sender() is not self.camera_thread:
            return
        self.camera_thread = None
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

    def on_frame_ready(self, q_image: QImage):
        """Отображает кадр с камеры со скруглёнными углами."""
        if self.camera_thread is None or q_image.isNull():
            return
        label_size = self.camera_preview_label.size()
        scaled = q_image.scaled(
            label_size.width(), label_size.height(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        rounded = self._rounded_image(scaled, radius=8)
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
