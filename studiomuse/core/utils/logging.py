"""StudioMuse logging without import-time side effects.

Importing this module touches neither GIMP, the filesystem nor the root
logger. The studio logger configures itself lazily on first use, and
``Gimp.message`` is imported only when a caller explicitly asks for a
user-visible message.
"""

import logging
from enum import Enum, auto
from pathlib import Path
from typing import Optional

_LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
_LOG_DIRECTORY = "logs"
_LOG_FILE_NAME = "studiomuse.log"

class LogLevel(Enum):
    INFO = auto()
    WARNING = auto()
    ERROR = auto()
    DEBUG = auto()

def _gimp_log_directory() -> Optional[Path]:
    """``<GIMP user dir>/studiomuse/logs``, or None when GIMP is unavailable.

    Tests and tools run without a live GIMP; any failure downgrades
    logging to stderr instead of raising.
    """
    try:
        from core.storage.user_data_directory import UserDataDirectory

        return UserDataDirectory.for_gimp().path_for(_LOG_DIRECTORY)
    except Exception:  # noqa: BLE001 - no GIMP means no log file, never a crash
        return None

def setup_studio_logger(name: Optional[str] = None) -> logging.Logger:
    logger = logging.getLogger(name or "studiomuse")

    if logger.handlers:
        return logger

    formatter = logging.Formatter(_LOG_FORMAT, _DATE_FORMAT)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    handlers = [logging.StreamHandler()]
    log_directory = _gimp_log_directory()
    if log_directory is not None:
        try:
            log_directory.mkdir(parents=True, exist_ok=True)
            handlers.append(logging.FileHandler(log_directory / _LOG_FILE_NAME, encoding="utf-8"))
        except OSError:
            pass

    for handler in handlers:
        handler.setFormatter(formatter)
        handler.setLevel(logging.DEBUG)
        logger.addHandler(handler)

    return logger

def _show_to_user(message: str, prefix: str) -> None:
    from gi.repository import Gimp

    Gimp.message(f"{prefix}{message}")

def _log(message: str, level: LogLevel, logger_name: Optional[str] = None, user_visible: bool = False):
    logger = setup_studio_logger(logger_name)

    # Developer logging
    getattr(logger, level.name.lower())(message)

    # User logging
    if user_visible and level != LogLevel.DEBUG:
        prefix = f"{level.name.capitalize()}: " if level in (LogLevel.ERROR, LogLevel.WARNING) else ""
        try:
            _show_to_user(message, prefix)
        except Exception:  # noqa: BLE001 - the popup is best-effort, the log record is kept
            pass

def log_error(message: str, exception: Optional[Exception] = None, logger_name: Optional[str] = None, user_visible: bool = True):
    _log(f"{message}: {str(exception)}" if exception else message, LogLevel.ERROR, logger_name, user_visible)

def log_warning(message: str, logger_name: Optional[str] = None, user_visible: bool = True):
    _log(message, LogLevel.WARNING, logger_name, user_visible)

def log_info(message: str, logger_name: Optional[str] = None, user_visible: bool = False):
    _log(message, LogLevel.INFO, logger_name, user_visible)

def log_debug(message: str, logger_name: Optional[str] = None):
    _log(message, LogLevel.DEBUG, logger_name, False)
