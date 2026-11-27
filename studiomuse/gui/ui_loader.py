"""Load Gtk.Builder UI files by path.

Replaces the path handling of ``core.utils.ui.UILoader`` (review 03,
Structure "Split of core/utils/ui.py"): the UI root directory is injected
instead of derived from this file's location, and a missing XML raises
``FileNotFoundError`` naming the path instead of a bare GLib error.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - gi only exists inside GIMP
    from gi.repository import Gtk


class UILoader:
    """Load the main window shell and per-category notebooks from XML."""

    def __init__(self, ui_root: Path) -> None:
        self._ui_root = Path(ui_root)

    def load_main_window(self) -> Gtk.Builder:
        """Load ``<ui_root>/main_window.xml`` into a fresh builder."""
        return self._load(self._ui_root / "main_window.xml")

    def load_notebook(self, category_id: str) -> Gtk.Builder:
        """Load ``<ui_root>/<category_id>/<category_id>_notebook.xml``."""
        return self._load(self._ui_root / category_id / f"{category_id}_notebook.xml")

    @staticmethod
    def _load(path: Path) -> Gtk.Builder:
        if not path.is_file():
            # Checked before any gi import so callers can probe paths gi-free.
            raise FileNotFoundError(f"UI file not found: {path}")
        # Imported here so this module stays importable without gi.
        from gi.repository import Gtk

        builder = Gtk.Builder()
        builder.add_from_file(str(path))
        return builder
