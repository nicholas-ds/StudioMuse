"""Settings tab UI: three widgets bound to a SettingsService.

Every edit restarts a 500 ms debounce; when it fires, the width and
height entries are parsed and, together with the selected unit, pushed
to the service, which persists them. Invalid or partial input is
ignored with a debug log and never written (review 04 bugs 2, 8, 11).
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from core.measure.number_parser import NumberParser
from core.measure.units import Unit
from core.settings.settings_models import CanvasSettings
from core.settings.settings_store import SettingsService

logger = logging.getLogger(__name__)

_DEBOUNCE_MS = 500
# Strictly positive so that 0 and negatives are rejected by the parser.
_MIN_DIMENSION = 1e-6


class SettingsPanel:
    """Bind the canvas width, height and unit widgets to a SettingsService."""

    def __init__(
        self,
        builder: Any,
        service: SettingsService,
        parser: NumberParser,
    ) -> None:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import GLib

        self._glib = GLib
        self._service = service
        self._parser = parser
        self._debounce_source_id: Optional[int] = None

        self._width_entry = builder.get_object("canvasPhysicalWidth")
        self._height_entry = builder.get_object("canvasPhysicalHeight")
        self._unit_combo = builder.get_object("canvasPhysicalUnit")

        self._fill_unit_combo()
        self._show(service.current())
        self._connect_signals()
        logger.info("Settings panel initialized")

    def cleanup(self) -> None:
        """Drop a pending debounce timer; called by the window manager on shutdown."""
        if self._debounce_source_id is not None:
            self._glib.source_remove(self._debounce_source_id)
            self._debounce_source_id = None

    def _fill_unit_combo(self) -> None:
        """Fill the combo from the shared Unit catalog (ids are the values)."""
        for unit in Unit:
            self._unit_combo.append(unit.value, unit.label)

    def _show(self, settings: CanvasSettings) -> None:
        """Write the settings into the widgets."""
        self._width_entry.set_text(str(settings.width))
        self._height_entry.set_text(str(settings.height))
        self._unit_combo.set_active_id(settings.unit.value)

    def _connect_signals(self) -> None:
        """Run the debounce on any edit of the three widgets."""
        self._width_entry.connect("changed", self._on_field_changed)
        self._height_entry.connect("changed", self._on_field_changed)
        self._unit_combo.connect("changed", self._on_field_changed)

    def _on_field_changed(self, widget: Any) -> None:
        """Restart the 500 ms debounce; the file is written once typing settles."""
        self._restart_debounce()

    def _restart_debounce(self) -> None:
        self.cleanup()
        self._debounce_source_id = self._glib.timeout_add(
            _DEBOUNCE_MS, self._apply_from_widgets
        )

    def _apply_from_widgets(self) -> bool:
        """Debounce callback: parse the widgets and update the service."""
        self._debounce_source_id = None
        settings = self._collect_settings()
        if settings is not None:
            self._service.update(settings)
            logger.debug("Canvas settings applied: %r", settings)
        return False

    def _collect_settings(self) -> Optional[CanvasSettings]:
        """Parse the widgets; None (debug-logged) while input is invalid.

        The parser and Unit.parse guarantee finite positive dimensions
        and a real unit, so any accepted result is valid.
        """
        try:
            width = self._parser.parse(
                self._width_entry.get_text(), minimum=_MIN_DIMENSION
            )
            height = self._parser.parse(
                self._height_entry.get_text(), minimum=_MIN_DIMENSION
            )
            unit = Unit.parse(self._unit_combo.get_active_id())
        except ValueError as error:
            logger.debug("Ignoring incomplete or invalid canvas input: %s", error)
            return None
        return CanvasSettings(width=width, height=height, unit=unit)
