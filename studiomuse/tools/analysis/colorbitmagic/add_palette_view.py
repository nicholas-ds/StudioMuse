"""Add-palette tab view: show the draft, report the entry text.

Owns every widget of the Add Palette tab (review 03, Structure "GTK
layer") and renders a ``PhysicalPaletteDraft`` into the results text
view, always replacing the previous text so a stale draft can never
linger after a failed generate (finding 8). The Generate, Save and
Close clicks are declared in the XML and connected by the window
manager to the controller, not by this view.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from core.palette.palette_types import PhysicalPaletteDraft

if TYPE_CHECKING:  # pragma: no cover - gi only exists inside GIMP
    from gi.repository import Gtk

    from gui.widget_registry import WidgetRegistry

_WIDGET_IDS = (
    "paletteNameEntry",
    "resultsTextView",
    "saveButton",
    "generateButton",
    "analysisNotebook",
)
_DEMYSTIFY_PAGE = 0
_ADD_PALETTE_PAGE = 1


class AddPaletteTabView:
    """Show the generated palette draft and read the description entry."""

    def __init__(self, builder: Gtk.Builder, widgets: WidgetRegistry) -> None:
        self._widgets = widgets.collect(builder, _WIDGET_IDS)

    def read_entry_text(self) -> str:
        """Return the trimmed palette description the user typed."""
        entry = self._widgets["paletteNameEntry"]
        return entry.get_text().strip()

    def show_draft(self, draft: PhysicalPaletteDraft) -> None:
        """Render ``draft`` into the results text view, replacing old text."""
        self._set_text(self._format_draft(draft))

    def clear_draft(self) -> None:
        """Empty the results text view."""
        self._set_text("")

    def show_error(self, text: str) -> None:
        """Show ``text`` in the text view, dropping any stale draft."""
        self._set_text(text)

    def set_busy(self, busy: bool) -> None:
        """Disable Generate and Save while a request runs."""
        self._widgets["generateButton"].set_sensitive(not busy)
        self._widgets["saveButton"].set_sensitive(not busy)

    def go_to_demystify_tab(self) -> None:
        """Switch the analysis notebook back to the demystify page."""
        notebook = self._widgets["analysisNotebook"]
        notebook.set_current_page(_DEMYSTIFY_PAGE)

    def go_to_add_palette_tab(self) -> None:
        """Switch the analysis notebook to the add-palette page."""
        self._widgets["analysisNotebook"].set_current_page(_ADD_PALETTE_PAGE)

    @staticmethod
    def _format_draft(draft: PhysicalPaletteDraft) -> str:
        piece_count = (
            "Unknown" if draft.piece_count is None else str(draft.piece_count)
        )
        lines = [
            f"PALETTE: {draft.name}",
            f"Number of Colors: {piece_count}",
            "",
            "COLORS:",
        ]
        lines.extend(f"  • {color}" for color in draft.colors)
        if draft.notes:
            lines.extend(["", "Notes:", draft.notes])
        return "\n".join(lines)

    def _set_text(self, text: str) -> None:
        text_view = self._widgets["resultsTextView"]
        buffer = text_view.get_buffer()
        buffer.set_text(text)
