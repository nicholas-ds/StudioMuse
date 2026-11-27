"""Atomic JSON reading and writing.

Every save goes through a temp file in the target directory and
``os.replace``, so a crash or a serialization error mid-write leaves the
previous file intact (review 02 M4). Every load of an undecodable or
invalid file moves that file aside under a ``.corrupt-`` name instead of
leaving it in place, so the next save cannot silently overwrite damaged
data that was never read (review 04 bug 4).
"""

import json
import logging
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional


class JsonSaveError(OSError):
    """A JSON file could not be written; ``cause`` holds the original error."""

    def __init__(self, message: str, cause: BaseException) -> None:
        super().__init__(message)
        self.cause = cause


class JsonFileStore:
    """Read and write JSON files atomically; corrupt files are moved aside."""

    def __init__(self, now: Callable[[], datetime] = datetime.now) -> None:
        self._now = now

    def save(self, path: Path, data: Any, indent: Optional[int] = None) -> None:
        """Write ``data`` as UTF-8 JSON to ``path`` atomically.

        Raises JsonSaveError on any serialization or write error; the
        previous content of ``path`` stays untouched in that case.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        temp_path: Optional[Path] = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=path.parent,
                prefix=f"{path.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temp_path = Path(handle.name)
                json.dump(data, handle, indent=indent, allow_nan=False, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, path)
            temp_path = None
        except Exception as error:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
            raise JsonSaveError(f"could not save {path}: {error}", error) from error

    def load(self, path: Path, default: Any) -> Any:
        """Return the parsed JSON at ``path``, or ``default`` if unreadable.

        A missing file returns ``default``. Invalid JSON or undecodable
        bytes are moved aside to ``<name>.corrupt-<YYYYmmdd-HHMMSS>`` and
        ``default`` is returned; the corrupt bytes are preserved in the
        renamed file.
        """
        try:
            with open(path, encoding="utf-8") as handle:
                return json.load(handle)
        except FileNotFoundError:
            return default
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            self._handle_corrupt(path, error)
            return default

    def _handle_corrupt(self, path: Path, error: Exception) -> None:
        moved_to = self._move_aside(path)
        if moved_to is None:
            logging.getLogger(__name__).error(
                "Corrupt JSON at %s (%s) and it could not be moved aside", path, error
            )
            return
        logging.getLogger(__name__).warning(
            "Corrupt JSON at %s (%s); original bytes kept at %s", path, error, moved_to
        )

    def _move_aside(self, path: Path) -> Optional[Path]:
        stamp = self._now().strftime("%Y%m%d-%H%M%S")
        candidate = path.with_name(f"{path.name}.corrupt-{stamp}")
        counter = 2
        while candidate.exists():
            candidate = path.with_name(f"{path.name}.corrupt-{stamp}-{counter}")
            counter += 1
        try:
            path.rename(candidate)
        except OSError:
            return None
        return candidate
