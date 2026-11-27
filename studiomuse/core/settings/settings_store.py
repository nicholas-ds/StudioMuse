"""Persistence and change notification for canvas settings.

SettingsStore reads and writes the user's settings.json atomically in
the user data folder (never inside the plug-in folder, review 04 bugs
1 and 4). SettingsService holds the current value, persists updates and
notifies subscribers; it is a plain object injected where needed, not
a singleton, and no getter touches the disk.
"""

import logging
from pathlib import Path
from typing import Callable, List

from core.settings.settings_models import CanvasSettings
from core.storage.json_file_store import JsonFileStore
from core.storage.user_data_directory import UserDataDirectory

logger = logging.getLogger(__name__)


class SettingsStore:
    """Loads and saves CanvasSettings as JSON at one fixed path."""

    def __init__(self, path: Path, json_store: JsonFileStore) -> None:
        self._path = path
        self._json_store = json_store

    @classmethod
    def for_gimp(cls) -> "SettingsStore":
        """Build the store for the running GIMP user data folder."""
        return cls(
            path=UserDataDirectory.for_gimp().path_for("settings.json"),
            json_store=JsonFileStore(),
        )

    def load(self) -> CanvasSettings:
        """Return the stored settings, or the defaults when missing or corrupt."""
        return CanvasSettings.from_dict(self._json_store.load(self._path, default=None))

    def save(self, settings: CanvasSettings) -> None:
        """Write the settings atomically; raises OSError on failure."""
        self._json_store.save(self._path, settings.to_dict(), indent=2)


class SettingsService:
    """Holds the current canvas settings, persists updates, notifies subscribers."""

    def __init__(self, store: SettingsStore) -> None:
        self._store = store
        self._current: CanvasSettings = store.load()
        self._subscribers: List[Callable[[CanvasSettings], None]] = []

    def current(self) -> CanvasSettings:
        """Return the settings currently in force."""
        return self._current

    def update(self, settings: CanvasSettings) -> bool:
        """Persist and publish new settings; return False when they are invalid."""
        if not settings.is_valid():
            logger.debug("Rejected invalid canvas settings: %r", settings)
            return False
        self._store.save(settings)
        self._current = settings
        self._notify()
        return True

    def subscribe(self, callback: Callable[[CanvasSettings], None]) -> None:
        """Register a callback run with the new settings after each valid update."""
        self._subscribers.append(callback)

    def _notify(self) -> None:
        for callback in self._subscribers:
            try:
                callback(self._current)
            except Exception as error:  # noqa: BLE001
                logger.error("Settings subscriber %r failed: %s", callback, error)
