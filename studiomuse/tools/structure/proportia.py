"""Proportia panel: sqrt(2) scaling plus the saved-measurement list.

Calculate keeps the full-precision ``ScaleResult`` and its unit; Save
stores exactly that result instead of re-parsing the rounded display
text (review 04 bugs 8, 9, 10, 13). Routine results are logged, never
popped up; calculation errors go to the result label.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional, Tuple

from core.measure.measurement_store import MeasurementEdits, MeasurementStore
from core.measure.number_parser import NumberParseError, NumberParser
from core.measure.scaling import ScaleResult, ScalingCalculator
from core.measure.units import Unit
from core.models.measurement_models import Measurement, MeasurementCollection
from core.storage.json_file_store import JsonSaveError
from core.utils.logging import log_debug, log_error, log_info
from gui.css_loader import CssLoader
from gui.dropdown_filler import DropdownFiller
from gui.message_presenter import MessagePresenter
from gui.widget_registry import WidgetRegistry
from tools.structure.measurement_list_view import MeasurementListView

_PLUGIN_ROOT = Path(__file__).resolve().parents[2]
_CSS_PATH = _PLUGIN_ROOT / "ui" / "structure" / "proportia.css"
_POPUP_PATH = _PLUGIN_ROOT / "ui" / "structure" / "proportiaPopup.xml"
_DEFAULT_UNIT = "cm"
_NEW_GROUP_ITEM = "+ New Group"

_WIDGET_IDS = (
    "unitDropdown",
    "measurementValueEntry",
    "addMeasurementButton",
    "generatedDimension",
    "measurementNameEntry",
    "saveDimensionButton",
    "groupDropdownSidebar",
    "newGroupName",
    "measurementGroupBox",
    "startMeasuringButton",
)


class ProportiaUI:
    """Wire the Proportia sidebar widgets to ScalingCalculator and MeasurementStore."""

    def __init__(self, builder: Any) -> None:
        # Imported here so this module stays importable without gi.
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import GLib

        self._glib = GLib
        CssLoader().load(_CSS_PATH)
        self._widgets = WidgetRegistry().collect(builder, _WIDGET_IDS)
        self._calculator = ScalingCalculator(NumberParser())
        self._messages = MessagePresenter()
        self._groups = DropdownFiller("-- Select Group --")
        self._last_result: Optional[ScaleResult] = None

        self._fill_unit_dropdown()
        self._widgets["newGroupName"].set_visible(False)
        self._widgets["newGroupName"].hide()

        self.store = MeasurementStore.for_gimp()
        # Set before any UI method can read it; the idle load replaces this.
        self.collection = MeasurementCollection(name="Imported Measurements")
        self.list_view = MeasurementListView(
            self._widgets["measurementGroupBox"],
            self.on_measurement_renamed,
            self.on_measurement_deleted,
        )

        self._connect_signals()
        self._glib.idle_add(self.load_and_display_measurements)
        self._glib.idle_add(self.populate_group_dropdown)
        log_debug("Proportia panel initialized")

    def _fill_unit_dropdown(self) -> None:
        """Fill the unit combo from the shared Unit catalog (ids are the values)."""
        combo = self._widgets["unitDropdown"]
        for unit in Unit:
            combo.append(unit.value, unit.label)
        combo.set_active_id(_DEFAULT_UNIT)

    def _connect_signals(self) -> None:
        """Connect the sidebar widgets; the structure XML defines no <signal> tags."""
        self._widgets["addMeasurementButton"].connect("clicked", self.on_calculate_clicked)
        value_entry = self._widgets["measurementValueEntry"]
        value_entry.connect("activate", self.on_calculate_clicked)
        value_entry.connect("changed", self._on_input_changed)
        self._widgets["unitDropdown"].connect("changed", self._on_input_changed)
        self._widgets["saveDimensionButton"].connect("clicked", self.on_save_dimension_clicked)
        self._widgets["groupDropdownSidebar"].connect("changed", self.on_group_dropdown_changed)
        self._widgets["startMeasuringButton"].connect("clicked", self.on_start_measuring_clicked)

    def _on_input_changed(self, widget: Any) -> None:
        """New input text or a new unit invalidates the last calculated result."""
        self._last_result = None

    def on_calculate_clicked(self, widget: Any) -> None:
        """Scale the entered value; the exact result is kept for Save."""
        raw_text = self._widgets["measurementValueEntry"].get_text()
        unit = self._widgets["unitDropdown"].get_active_id() or _DEFAULT_UNIT
        try:
            result = self._calculator.scale_by_sqrt2(raw_text, unit)
        except NumberParseError as error:
            self._last_result = None
            self._widgets["generatedDimension"].set_text(str(error))
            return
        self._last_result = result
        self._widgets["generatedDimension"].set_text(result.display_text())
        log_debug(f"Calculated {raw_text!r} {unit} -> {result.value!r} {unit}")

    def on_save_dimension_clicked(self, button: Any) -> None:
        """Save the last calculated result with its exact value and unit."""
        name = self._widgets["measurementNameEntry"].get_text().strip()
        if not name:
            self._messages.show_info(None, "Enter a dimension name.")
            return
        if self._last_result is None:
            self._messages.show_info(None, "Calculate a value first.")
            return
        measurement = Measurement(
            name=name,
            value=self._last_result.value,
            unit=self._last_result.unit,
            group=self._selected_group(),
        )
        self.collection.add_measurement(measurement)
        if not self._save_collection("Failed to save measurement"):
            return
        log_info(f"Measurement '{name}' saved as {self._last_result.value} {self._last_result.unit}")
        self._messages.show_info(None, f"Measurement '{name}' saved successfully")
        self._widgets["measurementNameEntry"].set_text("")
        self._widgets["measurementValueEntry"].set_text("")
        self._widgets["generatedDimension"].set_text("")
        self.load_and_display_measurements()
        self.populate_group_dropdown()

    def _selected_group(self) -> str:
        """The chosen group; a typed new-group name or 'Default' otherwise."""
        selected = self._groups.selected_name(self._widgets["groupDropdownSidebar"])
        if selected == _NEW_GROUP_ITEM:
            return self._widgets["newGroupName"].get_text().strip() or "Default"
        return selected or "Default"

    def on_group_dropdown_changed(self, combo: Any) -> None:
        """Show the new-group entry only while '+ New Group' is selected."""
        wanted = combo.get_active_text() == _NEW_GROUP_ITEM
        entry = self._widgets["newGroupName"]
        entry.set_visible(wanted)
        if wanted:
            entry.show()
        else:
            entry.hide()

    def populate_group_dropdown(self) -> None:
        """Rebuild the group choices, keeping the current selection active."""
        combo = self._widgets["groupDropdownSidebar"]
        previous = self._groups.selected_name(combo)
        self._groups.fill(combo, [*self.collection.get_groups(), _NEW_GROUP_ITEM])
        if previous:
            self._groups.select(combo, previous)

    def load_and_display_measurements(self) -> None:
        """Load measurements through the store and rebuild the list UI."""
        self.collection = self.store.load()
        self.list_view.render(self.collection)

    def get_measurements_file_path(self) -> str:
        """Saved-dimensions path (the measure popup still reads it)."""
        return str(self.store.path)

    def on_measurement_renamed(self, measurement: Measurement, new_name: str) -> None:
        """Apply an inline rename from the list view and persist it."""
        old_name = measurement.name
        self.collection = MeasurementEdits.rename(self.collection, measurement, new_name)
        if not self._save_collection("Failed to save changes"):
            return
        self.list_view.render(self.collection)
        log_info(f"Renamed measurement from '{old_name}' to '{new_name}'")

    def on_measurement_deleted(self, measurement: Measurement) -> None:
        """Apply a delete from the list view and persist it."""
        self.collection = MeasurementEdits.remove(self.collection, measurement)
        if not self._save_collection("Failed to save changes"):
            return
        self.list_view.render(self.collection)
        self.populate_group_dropdown()

    def _save_collection(self, error_message: str) -> bool:
        """Persist the collection through the store; False after an error dialog."""
        try:
            self.store.save(self.collection)
        except JsonSaveError:
            log_error(error_message, user_visible=False)
            self._messages.show_error(None, error_message)
            return False
        return True

    def show_measurement_popup(
        self,
        measurement_value: float = 0.0,
        unit: str = "px",
        parent_widget: Any = None,
    ) -> Optional[Tuple[Any, Any]]:
        """Open the measure popup; wiring kept as is (the popup task fixes it)."""
        # Imported here so this module stays importable without gi.
        from gi.repository import Gtk
        from tools.structure.harmonicMeasure import HarmonicMeasureUI

        try:
            builder = Gtk.Builder()
            builder.add_from_file(str(_POPUP_PATH))
            dialog = next(
                obj for obj in builder.get_objects() if isinstance(obj, Gtk.Dialog)
            )
            parent = parent_widget.get_toplevel() if parent_widget else None
            if isinstance(parent, Gtk.Window):
                dialog.set_transient_for(parent)
            HarmonicMeasureUI(builder, dialog, parent_widget, self)
            value_label = builder.get_object("measurementValueLabel")
            if value_label is not None:
                value_label.set_text(f"{measurement_value:.2f} {unit}")
            dialog.show()
            return dialog, builder
        except Exception as error:  # noqa: BLE001 - a broken popup must not kill the panel
            log_error(f"Failed to open the measurement popup: {error}", user_visible=False)
            return None, None

    def on_start_measuring_clicked(self, button: Any) -> None:
        """Open the measure popup from the Start Measuring button."""
        log_info("Starting Harmonic Measure tool")
        popup_window, _builder = self.show_measurement_popup(parent_widget=button)
        if popup_window:
            log_debug("Harmonic Measure popup window opened successfully")
        else:
            log_error("Failed to open the measurement popup window", user_visible=False)
