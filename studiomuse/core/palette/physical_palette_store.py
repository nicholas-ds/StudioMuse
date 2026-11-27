"""Safe storage for physical palettes as JSON files in one directory.

File names are derived from palette names through ``file_name_for``, so an
LLM-produced name can never create subdirectories, escape the directory
or produce an illegal Windows name (review 03 finding 6). Loading never
invents fallback data: a missing palette raises instead (finding 4).
"""

import re
from pathlib import Path
from typing import Any

from core.palette.palette_types import PhysicalPaletteDraft
from core.storage.json_file_store import JsonFileStore

_FALLBACK_STEM = "palette"


class PaletteNotFoundError(LookupError):
    """No stored physical palette file carries this name."""


class PhysicalPaletteStore:
    """Save, list and load physical palette drafts as JSON files."""

    def __init__(self, directory: Path, json_store: JsonFileStore) -> None:
        self._directory = directory
        self._json_store = json_store

    @staticmethod
    def file_name_for(name: str) -> str:
        """Return a safe file name for ``name``.

        Keeps letters, digits, space, "-" and "_", collapses whitespace to
        "_", strips leading dots, and falls back to "palette" when nothing
        remains, so the result can never contain a path separator. Edge
        whitespace is dropped first so no file name starts or ends with "_".
        """
        kept = "".join(
            char
            for char in name.strip()
            if char.isalpha() or char.isdigit() or char in " -_"
        )
        collapsed = re.sub(r"\s+", "_", kept)
        stem = collapsed.lstrip(".") or _FALLBACK_STEM
        return f"{stem}.json"

    def save(self, draft: PhysicalPaletteDraft) -> Path:
        """Write ``draft`` into the directory and return the file path.

        Raises ValueError if the resolved path would leave the directory.
        """
        path = self._directory / self.file_name_for(draft.name)
        path.resolve().relative_to(self._directory.resolve())
        self._json_store.save(
            path,
            {
                "name": draft.name,
                "colors": list(draft.colors),
                "piece_count": draft.piece_count,
                "notes": draft.notes,
            },
        )
        return path

    def list_names(self) -> tuple[str, ...]:
        """Return the stored palette names, sorted; unreadable files are skipped."""
        names = [
            self._stored_name(path, data)
            for path, data in self._readable_files()
        ]
        return tuple(sorted(names))

    def load_color_names(self, name: str) -> tuple[str, ...]:
        """Return the color names of the palette stored under ``name``.

        "colors" entries may be strings or old-format dicts with a "name"
        key. Raises PaletteNotFoundError when no file stores that name.
        """
        for path, data in self._readable_files():
            if self._stored_name(path, data) == name:
                return self._color_names(data)
        raise PaletteNotFoundError(name)

    def _readable_files(self) -> list[tuple[Path, dict[str, Any]]]:
        """Return (path, data) for every *.json file that parses to an object."""
        pairs: list[tuple[Path, dict[str, Any]]] = []
        for path in sorted(self._directory.glob("*.json")):
            data = self._json_store.load(path, default=None)
            if isinstance(data, dict):
                pairs.append((path, data))
        return pairs

    @staticmethod
    def _stored_name(path: Path, data: dict[str, Any]) -> str:
        """Return the stored "name", or the file stem when it is missing."""
        stored = data.get("name")
        if isinstance(stored, str) and stored:
            return stored
        return path.stem

    @staticmethod
    def _color_names(data: dict[str, Any]) -> tuple[str, ...]:
        """Return the color names of a palette object, skipping junk entries."""
        colors = data.get("colors")
        if not isinstance(colors, (list, tuple)):
            return ()
        names = []
        for entry in colors:
            if isinstance(entry, str):
                names.append(entry)
            elif isinstance(entry, dict) and isinstance(entry.get("name"), str):
                names.append(entry["name"])
        return tuple(names)
