"""Settings-aware logger wrapper for normify."""

from __future__ import annotations

import logging
from typing import Any

from normify.api.settings import get_settings


class NormifyLogger:
    """Wrapper around ``logging.Logger`` gated by ``NormifySettings.logging_enabled``."""

    def __init__(
        self,
        name: str = "normify",
        logger: logging.Logger | None = None,
    ) -> None:
        self._logger = logger if logger is not None else logging.getLogger(name)
        self._handler: logging.Handler | None = None

    @property
    def logger(self) -> logging.Logger:
        """Return the underlying standard ``logging.Logger``."""
        return self._logger

    def is_enabled(self) -> bool:
        """Return whether logging is currently enabled in settings."""
        return get_settings().logging_enabled

    def _ensure_handler(self, log_format: str) -> None:
        if self._handler is None and not self._logger.handlers:
            self._handler = logging.StreamHandler()
            self._logger.addHandler(self._handler)
        if self._handler is not None:
            self._handler.setFormatter(logging.Formatter(log_format))

    def _emit(self, level: int, msg: object, *args: Any, **kwargs: Any) -> None:
        settings = get_settings()
        if not settings.logging_enabled:
            return
        self._logger.setLevel(getattr(logging, settings.log_level))
        self._ensure_handler(settings.log_format)
        self._logger.log(level, msg, *args, **kwargs)

    def log(self, level: int, msg: object, *args: Any, **kwargs: Any) -> None:
        """Log ``msg`` at ``level`` if logging is enabled."""
        self._emit(level, msg, *args, **kwargs)

    def debug(self, msg: object, *args: Any, **kwargs: Any) -> None:
        """Log a DEBUG message if logging is enabled."""
        self._emit(logging.DEBUG, msg, *args, **kwargs)

    def info(self, msg: object, *args: Any, **kwargs: Any) -> None:
        """Log an INFO message if logging is enabled."""
        self._emit(logging.INFO, msg, *args, **kwargs)

    def warning(self, msg: object, *args: Any, **kwargs: Any) -> None:
        """Log a WARNING message if logging is enabled."""
        self._emit(logging.WARNING, msg, *args, **kwargs)

    def error(self, msg: object, *args: Any, **kwargs: Any) -> None:
        """Log an ERROR message if logging is enabled."""
        self._emit(logging.ERROR, msg, *args, **kwargs)

    def critical(self, msg: object, *args: Any, **kwargs: Any) -> None:
        """Log a CRITICAL message if logging is enabled."""
        self._emit(logging.CRITICAL, msg, *args, **kwargs)

    def exception(self, msg: object, *args: Any, **kwargs: Any) -> None:
        """Log an ERROR message with exception info if logging is enabled."""
        kwargs.setdefault("exc_info", True)
        self._emit(logging.ERROR, msg, *args, **kwargs)


def get_logger(name: str = "normify") -> NormifyLogger:
    """Return a ``NormifyLogger`` instance for ``name``."""
    return NormifyLogger(name=name)
