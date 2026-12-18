"""Настройка стандартного журналирования приложения IAMOS.

Модуль настраивает именованный логгер ``iamos`` поверх стандартного модуля
``logging``: консольный вывод (stderr), опциональный ротируемый файл и
уровень через переменную окружения ``IAMOS_LOG_LEVEL`` (по умолчанию INFO).

Для нового кода используйте ``get_logger(__name__)`` и обычные методы
``debug/info/warning/error``. Функция ``logger(component, level, message)``
оставлена для совместимости с существующими вызовами.
"""

from __future__ import annotations

import logging
import os
import re
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

APP_LOGGER_NAME = "iamos"
DEFAULT_FORMAT = "%(asctime)s [%(levelname)s] [%(name)s] %(message)s"
DEFAULT_DATEFMT = "%Y-%m-%d %H:%M:%S"
DEFAULT_LEVEL = logging.INFO
DEFAULT_LOG_MAX_BYTES = 5 * 1024 * 1024
DEFAULT_LOG_BACKUP_COUNT = 3

_LEVEL_ALIASES = {
    "WARN": logging.WARNING,
    "FATAL": logging.CRITICAL,
    "TRACE": logging.DEBUG,
    "INFO|ERROR": logging.WARNING,
}

_INVALID_LOGGER_CHARS_RE = re.compile(r"[^A-Za-z0-9_.-]+")

_configured = False
_file_handler: logging.Handler | None = None


def _resolve_level(level: int | str | None) -> int:
    if level is None:
        level = os.getenv("IAMOS_LOG_LEVEL", "INFO")
    if isinstance(level, int):
        return level

    name = str(level).strip().upper()
    if name in _LEVEL_ALIASES:
        return _LEVEL_ALIASES[name]
    resolved = logging.getLevelName(name)
    if isinstance(resolved, int):
        return resolved
    return DEFAULT_LEVEL


def _normalize_component(name: object) -> str:
    component = _INVALID_LOGGER_CHARS_RE.sub(".", str(name or ""))
    return component.strip(".") or "app"


def _console_stream():
    stream = sys.stderr
    if stream is None:
        stream = sys.stdout
    return stream


def configure_logging(
    level: int | str | None = None,
    log_file: str | os.PathLike[str] | None = None,
    *,
    max_bytes: int = DEFAULT_LOG_MAX_BYTES,
    backup_count: int = DEFAULT_LOG_BACKUP_COUNT,
) -> logging.Logger:
    """Настраивает логирование приложения (идемпотентно).

    Повторный вызов обновляет уровень и при необходимости добавляет файловый
    обработчик. Файл пишется в UTF-8 с ротацией.
    """
    global _configured, _file_handler

    app_logger = logging.getLogger(APP_LOGGER_NAME)
    target_level = _resolve_level(level)
    app_logger.setLevel(target_level)
    app_logger.propagate = False

    formatter = logging.Formatter(DEFAULT_FORMAT, datefmt=DEFAULT_DATEFMT)

    if not _configured:
        stream = _console_stream()
        if stream is not None:
            console_handler = logging.StreamHandler(stream)
            console_handler.setFormatter(formatter)
            app_logger.addHandler(console_handler)
        elif not app_logger.handlers:
            app_logger.addHandler(logging.NullHandler())
        _configured = True

    if log_file is not None:
        path = Path(log_file)
        if _file_handler is None or getattr(_file_handler, "baseFilename", None) != str(path.resolve()):
            if _file_handler is not None:
                app_logger.removeHandler(_file_handler)
                _file_handler.close()
                _file_handler = None
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                file_handler = RotatingFileHandler(
                    path,
                    maxBytes=max_bytes,
                    backupCount=backup_count,
                    encoding="utf-8",
                )
            except OSError as error:
                app_logger.warning("Не удалось открыть файл журнала %s: %s", path, error)
            else:
                file_handler.setFormatter(formatter)
                app_logger.addHandler(file_handler)
                _file_handler = file_handler

    return app_logger


def get_logger(name: str | None = None) -> logging.Logger:
    """Возвращает стандартный логгер приложения или его дочерний логгер."""
    if not _configured:
        configure_logging()
    if not name:
        return logging.getLogger(APP_LOGGER_NAME)
    if name.startswith(f"{APP_LOGGER_NAME}.") or name == APP_LOGGER_NAME:
        return logging.getLogger(name)
    return logging.getLogger(f"{APP_LOGGER_NAME}.{_normalize_component(name)}")


def logger(object: str = "app", type: object = "INFO", message: object = "") -> None:
    """Совместимая обёртка над ``logging``.

    Поддерживает формы ``logger(component, level, message)`` и
    ``logger(component, message)``. Уровни — стандартные (DEBUG/INFO/
    WARNING/ERROR/CRITICAL) и распространённые алиасы (WARN, FATAL).
    """
    level_text = str(type).strip().upper() if isinstance(type, str) else type
    if message == "" and not (
        isinstance(level_text, int)
        or (isinstance(level_text, str) and (
            level_text in _LEVEL_ALIASES
            or isinstance(logging.getLevelName(level_text), int)
        ))
    ):
        message = type
        level_value = DEFAULT_LEVEL
    else:
        level_value = _resolve_level(type)

    get_logger(str(object)).log(level_value, "%s", message)
