"""Fill Gtk.ComboBoxText dropdowns and resolve the placeholder selection.

Replaces ``populate_dropdown`` from ``core.utils.ui`` (review 03 finding 4):
the placeholder is always the first entry and reads back as "no selection",
so a default dropdown can no longer be sent to the backend as if the user
had made a real choice.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Sequence

if TYPE_CHECKING:  # pragma: no cover - gi only exists inside GIMP
    from gi.repository import Gtk


class DropdownFiller:
    """Fill a combo with a leading placeholder and read real selections."""

    def __init__(self, placeholder: str) -> None:
        self._placeholder = placeholder

    def fill(self, combo: Gtk.ComboBoxText, names: Sequence[str]) -> None:
        """Replace the combo items with the placeholder followed by ``names``."""
        combo.remove_all()
        combo.append_text(self._placeholder)
        for name in names:
            combo.append_text(name)
        combo.set_active(0)

    def selected_name(self, combo: Gtk.ComboBoxText) -> str | None:
        """Return the active name, or ``None`` for nothing/placeholder active."""
        return self.resolve_selection(combo.get_active_text(), self._placeholder)

    def select(self, combo: Gtk.ComboBoxText, name: str) -> bool:
        """Activate the row whose text equals ``name``; False if absent."""
        model = combo.get_model()
        if model is None:
            return False
        for index, row in enumerate(model):
            if row[0] == name:
                combo.set_active(index)
                return True
        return False

    @staticmethod
    def resolve_selection(active_text: str | None, placeholder: str) -> str | None:
        """Map the active combo text to the chosen name (pure, testable)."""
        if active_text is None or active_text == placeholder:
            return None
        return active_text
