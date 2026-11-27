"""ColorBitMagic controller: wire the analysis views to their sources.

One short method per signal (review 03 "Structure"): the window manager
connects the XML signals to this object exactly once, every blocking
backend call runs through the injected BackgroundTaskRunner so the GTK
main thread never blocks, a placeholder dropdown counts as no selection,
a failed generate drops the draft before the request, and every failure
is shown to the user as an error.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from core.palette.palette_types import PhysicalPaletteDraft
from gui.dropdown_filler import DropdownFiller
from gui.widget_registry import WidgetRegistry
from tools.analysis.colorbitmagic.add_palette_view import AddPaletteTabView
from tools.analysis.colorbitmagic.demystify_view import DemystifyTabView
from tools.analysis.colorbitmagic.swatch_row import SwatchRow

if TYPE_CHECKING:  # pragma: no cover - gi only exists inside GIMP
    from gi.repository import Gtk

    from core.palette.gimp_palette_reader import GimpPaletteReader
    from core.palette.physical_palette_store import PhysicalPaletteStore
    from core.palette.reply_mapping import ReplyMapper
    from core.utils.api_client import BackendAPIClient
    from gui.background_task_runner import BackgroundTaskRunner

_DROPDOWN_PLACEHOLDER = "-- Select --"
_SELECT_BOTH_MESSAGE = "Select a GIMP palette and a physical palette."
_NO_DRAFT_MESSAGE = "Generate a palette first."
_BLANK_ENTRY_MESSAGE = "Enter the text describing the palette set first."


class ColorBitMagic:
    """Handle the analysis notebook signals for the ColorBitMagic tool."""

    # Built by set_builder, which the window manager runs before it
    # connects the XML signals, so every handler can use them directly.
    _demystify_view: DemystifyTabView
    _add_palette_view: AddPaletteTabView

    def __init__(
        self,
        reader: GimpPaletteReader,
        store: PhysicalPaletteStore,
        client: BackendAPIClient,
        runner: BackgroundTaskRunner,
        mapper: ReplyMapper,
    ) -> None:
        self._reader = reader
        self._store = store
        self._client = client
        self._runner = runner
        self._mapper = mapper
        self._draft: PhysicalPaletteDraft | None = None

    def set_builder(self, builder: Gtk.Builder) -> None:
        """Build both tab views and fill the dropdowns from the sources."""
        widgets = WidgetRegistry()
        self._demystify_view = DemystifyTabView(
            builder, widgets, DropdownFiller(_DROPDOWN_PLACEHOLDER)
        )
        self._add_palette_view = AddPaletteTabView(builder, widgets)
        self._refresh_dropdowns()

    def _refresh_dropdowns(self) -> None:
        """Refill both dropdowns with the current palette names."""
        self._demystify_view.fill_palettes(
            self._reader.list_names(), self._store.list_names()
        )

    def on_submit_clicked(self, button: Gtk.Button) -> None:
        """Start the demystify request for the two selected palettes."""
        view = self._demystify_view
        gimp_name = view.selected_gimp_palette()
        physical_name = view.selected_physical_palette()
        if gimp_name is None or physical_name is None:
            view.show_error(_SELECT_BOTH_MESSAGE)
            return
        try:
            colors = self._reader.read(gimp_name)
            names = self._store.load_color_names(physical_name)
        except LookupError as error:
            view.show_error(f"Cannot read the palettes: {error}")
            return
        view.set_busy(True)
        rgb_tuples = [
            (color.color.r, color.color.g, color.color.b) for color in colors
        ]

        def on_done(mappings: list[dict]) -> None:
            entries = self._mapper.map_mappings(mappings, colors)
            rows = [SwatchRow.from_entry(entry) for entry in entries]
            view.show_results(rows)
            view.set_busy(False)

        def on_error(error: Exception) -> None:
            view.show_error(str(error) or type(error).__name__)
            view.set_busy(False)

        self._runner.run(
            lambda: self._client.demystify(rgb_tuples, names), on_done, on_error
        )

    def on_generate_clicked(self, button: Gtk.Button) -> None:
        """Start creating a physical palette draft from the entry text."""
        view = self._add_palette_view
        entry_text = view.read_entry_text()
        if not entry_text:
            view.show_error(_BLANK_ENTRY_MESSAGE)
            return
        # Drop the previous draft before the request so a failed run can
        # never leave a stale palette behind for Save (review 03 finding 8).
        self._draft = None
        view.clear_draft()
        view.set_busy(True)

        def on_done(palette: dict) -> None:
            self._draft = self._mapper.map_palette(palette)
            view.show_draft(self._draft)
            view.set_busy(False)

        def on_error(error: Exception) -> None:
            view.show_error(str(error) or type(error).__name__)
            view.set_busy(False)

        self._runner.run(
            lambda: self._client.create_physical_palette(entry_text),
            on_done,
            on_error,
        )

    def on_save_clicked(self, button: Gtk.Button) -> None:
        """Store the draft, refresh the dropdowns and return to the first tab."""
        view = self._add_palette_view
        draft = self._draft
        if draft is None:
            view.show_error(_NO_DRAFT_MESSAGE)
            return
        try:
            self._store.save(draft)
        except (OSError, ValueError) as error:
            view.show_error(f"Cannot save the palette: {error}")
            return
        self._refresh_dropdowns()
        self._demystify_view.select_physical_palette(draft.name)
        view.go_to_demystify_tab()

    def on_add_physical_palette_clicked(self, button: Gtk.Button) -> None:
        """Jump to the add-palette tab; the button is a navigation shortcut."""
        self._add_palette_view.go_to_add_palette_tab()

    def on_close_clicked(self, button: Gtk.Button) -> None:
        """Leave the add-palette tab and return to the demystify view."""
        self._add_palette_view.go_to_demystify_tab()


def create_color_bit_magic() -> ColorBitMagic:
    """Build the controller with the production dependencies."""
    from core.palette.gimp_palette_reader import GimpPaletteReader
    from core.palette.physical_palette_store import PhysicalPaletteStore
    from core.palette.reply_mapping import ReplyMapper
    from core.storage.json_file_store import JsonFileStore
    from core.storage.user_data_directory import UserDataDirectory
    from core.utils.api_client import BackendAPIClient, HttpJsonTransport
    from gui.background_task_runner import BackgroundTaskRunner

    directory = UserDataDirectory.for_gimp().path_for(
        "physical_palettes", "colorBitMagic"
    )
    return ColorBitMagic(
        reader=GimpPaletteReader(),
        store=PhysicalPaletteStore(directory, JsonFileStore()),
        client=BackendAPIClient(HttpJsonTransport.from_environment(os.environ)),
        runner=BackgroundTaskRunner(),
        mapper=ReplyMapper(),
    )
