"""Demystify tab view: display data, report input, no business logic.

Owns every widget of the Demystify tab (review 03, Structure "GTK layer").
``row-selected`` and the swatch ``draw`` are connected exactly once here,
so selections can no longer stack handlers (findings 11 and 12). The
submit button's ``clicked`` is declared in the XML and connected by the
window manager to the controller, not by this view.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Sequence

from tools.analysis.colorbitmagic.swatch_row import SwatchRow

if TYPE_CHECKING:  # pragma: no cover - gi only exists inside GIMP
    from gi.repository import Gtk, cairo

    from gui.dropdown_filler import DropdownFiller
    from gui.widget_registry import WidgetRegistry

_WIDGET_IDS = (
    "paletteDropdown",
    "physicalPaletteDropdown",
    "submitButton",
    "controls",
    "resultListBox",
    "colorSwatch",
    "colorNameLabel",
    "rgbLabel",
    "physicalColorLabel",
    "mixingSuggestionsLabel",
)

_SWATCH_SIZE = (30, 20)
_BUSY_TEXT = "Working..."
_NO_SELECTION = (0.5, 0.5, 0.5)
_DETAIL_LABELS = (
    "colorNameLabel",
    "rgbLabel",
    "physicalColorLabel",
    "mixingSuggestionsLabel",
)


def _escape(text: str) -> str:
    # Imported here so this module stays importable without gi.
    from gi.repository import GLib

    return GLib.markup_escape_text(text)


class DemystifyTabView:
    """Render demystify results and report the user's palette choices."""

    def __init__(
        self,
        builder: Gtk.Builder,
        widgets: WidgetRegistry,
        dropdowns: DropdownFiller,
    ) -> None:
        # Imported here so this module stays importable without gi.
        from gi.repository import Gtk

        self._widgets = widgets.collect(builder, _WIDGET_IDS)
        self._dropdowns = dropdowns
        self._rows: tuple[SwatchRow, ...] = ()
        self._selected_index: int | None = None
        self._busy_label = Gtk.Label(label=_BUSY_TEXT)
        self._busy_label.set_no_show_all(True)
        self._widgets["controls"].pack_start(self._busy_label, False, False, 0)
        self._widgets["resultListBox"].connect(
            "row-selected", self._on_row_selected
        )
        self._widgets["colorSwatch"].connect("draw", self._on_swatch_draw)

    def fill_palettes(
        self, gimp_names: Sequence[str], physical_names: Sequence[str]
    ) -> None:
        """Replace both dropdown lists, each starting at its placeholder."""
        self._dropdowns.fill(self._widgets["paletteDropdown"], gimp_names)
        self._dropdowns.fill(
            self._widgets["physicalPaletteDropdown"], physical_names
        )

    def selected_gimp_palette(self) -> str | None:
        """Return the chosen GIMP palette, or None for no real selection."""
        return self._dropdowns.selected_name(self._widgets["paletteDropdown"])

    def selected_physical_palette(self) -> str | None:
        """Return the chosen physical palette, or None for no real selection."""
        return self._dropdowns.selected_name(
            self._widgets["physicalPaletteDropdown"]
        )

    def select_physical_palette(self, name: str) -> None:
        """Activate the physical palette named ``name`` when present."""
        self._dropdowns.select(self._widgets["physicalPaletteDropdown"], name)

    def show_results(self, rows: Sequence[SwatchRow]) -> None:
        """Replace the list with ``rows`` and select the first row once."""
        self._rows = tuple(rows)
        self._clear_details()
        list_box = self._widgets["resultListBox"]
        self._clear_list_box(list_box)
        for row in self._rows:
            list_box.add(self._build_row(row))
        list_box.show_all()
        first_row = list_box.get_row_at_index(0)
        if first_row is not None:
            # select_row emits row-selected once, which fills the details;
            # calling the handler again would duplicate the panel update.
            list_box.select_row(first_row)

    def show_error(self, text: str) -> None:
        """Show ``text`` in the right panel and drop stale results."""
        list_box = self._widgets["resultListBox"]
        self._clear_list_box(list_box)
        self._rows = ()
        self._clear_details()
        self._widgets["colorNameLabel"].set_markup(f"<b>{_escape(text)}</b>")

    def set_busy(self, busy: bool) -> None:
        """Disable the submit button and show the busy text while working."""
        self._widgets["submitButton"].set_sensitive(not busy)
        if busy:
            self._busy_label.show()
        else:
            self._busy_label.hide()

    def _on_row_selected(
        self, list_box: Gtk.ListBox, row: Gtk.ListBoxRow | None
    ) -> None:
        if row is None:
            return
        index = row.get_index()
        if not 0 <= index < len(self._rows):
            return
        self._selected_index = index
        self._show_details(self._rows[index])
        self._widgets["colorSwatch"].queue_draw()

    def _on_swatch_draw(self, widget: Gtk.DrawingArea, cr: Any) -> bool:
        rgb = self._selected_fill_rgb()
        cr.set_source_rgb(*rgb)
        cr.rectangle(
            0, 0, widget.get_allocated_width(), widget.get_allocated_height()
        )
        cr.fill()
        return False

    def _selected_fill_rgb(self) -> tuple[float, float, float]:
        if self._selected_index is None:
            return _NO_SELECTION
        return self._rows[self._selected_index].fill_rgb()

    def _show_details(self, row: SwatchRow) -> None:
        rgb_text = row.fill.to_hex() if row.fill is not None else "N/A"
        self._widgets["colorNameLabel"].set_markup(f"<b>{_escape(row.title)}</b>")
        self._widgets["rgbLabel"].set_markup(f"<b>RGB:</b> {rgb_text}")
        self._widgets["physicalColorLabel"].set_markup(
            f"<b>Physical:</b> {_escape(row.subtitle)}"
        )
        self._widgets["mixingSuggestionsLabel"].set_markup(
            f"<b>Mixing Suggestions:</b>\n{_escape(row.details)}"
        )

    def _clear_details(self) -> None:
        self._selected_index = None
        for widget_id in _DETAIL_LABELS:
            self._widgets[widget_id].set_text("")
        self._widgets["colorSwatch"].queue_draw()

    def _build_row(self, row: SwatchRow) -> Gtk.ListBoxRow:
        # Imported here so this module stays importable without gi.
        from gi.repository import Gtk

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        box.set_margin_start(10)
        box.set_margin_end(10)
        box.set_margin_top(5)
        box.set_margin_bottom(5)
        name_label = Gtk.Label(xalign=0)
        name_label.set_markup(f"<b>{_escape(row.title)}</b>")
        box.pack_start(name_label, True, True, 0)
        box.pack_end(self._build_swatch(row), False, False, 0)
        list_row = Gtk.ListBoxRow()
        list_row.add(box)
        return list_row

    def _build_swatch(self, row: SwatchRow) -> Gtk.DrawingArea:
        # Imported here so this module stays importable without gi.
        from gi.repository import Gtk

        area = Gtk.DrawingArea()
        area.set_size_request(*_SWATCH_SIZE)

        def paint(widget: Gtk.DrawingArea, cr: Any) -> bool:
            cr.set_source_rgb(*row.fill_rgb())
            cr.rectangle(
                0, 0, widget.get_allocated_width(), widget.get_allocated_height()
            )
            cr.fill()
            return False

        area.connect("draw", paint)
        return area

    @staticmethod
    def _clear_list_box(list_box: Gtk.ListBox) -> None:
        for child in list_box.get_children():
            list_box.remove(child)
