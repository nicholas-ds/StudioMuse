"""Dialog that names and files one scaled harmonic measurement.

Replaces HarmonicMeasureUI (harmonicMeasure.py): the value and unit come
from a ScaleResult computed by core.measure.scaling, the save target is
injected as a callback, and hiding the parent window happens in show()
so a constructor failure leaves the parent visible.
"""

from __future__ import annotations

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from typing import Callable, Sequence

from core.measure.scaling import ScaleResult
from core.measure.units import Unit
from core.models.measurement_models import Measurement
from gui.widget_registry import WidgetRegistry

_PLACEHOLDER_ITEM = "-- Choose a Group --"
_NEW_GROUP_ITEM = "++ Add New Group"
_DEFAULT_GROUP = "Default"
_NAME_PLACEHOLDER = "Enter a name"


class HarmonicMeasureDialog:
    """Presents one ScaleResult and turns user input into a Measurement."""

    def __init__(
        self,
        builder: Gtk.Builder,
        dialog: Gtk.Dialog,
        parent_window: Gtk.Window | None,
        result: ScaleResult,
        group_names: Sequence[str],
        on_save: Callable[[Measurement], None],
    ) -> None:
        self._dialog = dialog
        self._parent_window = parent_window
        self._result = result
        self._on_save = on_save
        self._widgets = WidgetRegistry().collect(
            builder,
            [
                "measurementNameEntry",
                "groupDropdown",
                "newGroupEntry",
                "measurementValueLabel",
                "measurementUnitDropdown",
                "saveButton",
                "cancelButton",
            ],
        )
        self._widgets["measurementValueLabel"].set_text(result.display_text())
        self._fill_unit_dropdown()
        self._fill_group_dropdown(group_names)
        self._connect_signals()
        if parent_window is not None:
            dialog.set_transient_for(parent_window)

    def show(self) -> None:
        """Hide the parent only after construction fully succeeded."""
        if self._parent_window is not None:
            self._parent_window.hide()
        self._dialog.show_all()

    def _fill_unit_dropdown(self) -> None:
        dropdown = self._widgets["measurementUnitDropdown"]
        dropdown.append_text(Unit.parse(self._result.unit).label)
        dropdown.set_active(0)
        dropdown.set_sensitive(False)

    def _fill_group_dropdown(self, group_names: Sequence[str]) -> None:
        dropdown = self._widgets["groupDropdown"]
        dropdown.remove_all()
        dropdown.append_text(_PLACEHOLDER_ITEM)
        dropdown.append_text(_NEW_GROUP_ITEM)
        for name in group_names:
            dropdown.append_text(name)
        dropdown.set_active(0)
        new_group_entry = self._widgets["newGroupEntry"]
        new_group_entry.set_no_show_all(True)
        new_group_entry.set_visible(False)

    def _connect_signals(self) -> None:
        self._widgets["groupDropdown"].connect("changed", self._on_group_changed)
        self._widgets["saveButton"].connect("clicked", self._on_save_clicked)
        self._widgets["cancelButton"].connect("clicked", self._on_cancel_clicked)
        self._dialog.connect("destroy", self._on_dialog_destroy)

    def _on_group_changed(self, combo: Gtk.ComboBoxText) -> None:
        self._widgets["newGroupEntry"].set_visible(
            combo.get_active_text() == _NEW_GROUP_ITEM
        )

    def _on_save_clicked(self, button: Gtk.Button) -> None:
        entry = self._widgets["measurementNameEntry"]
        name = entry.get_text().strip()
        if not name:
            entry.set_placeholder_text(_NAME_PLACEHOLDER)
            return
        self._on_save(
            Measurement(
                name=name,
                value=self._result.value,
                unit=self._result.unit,
                group=self._resolve_group(),
            )
        )
        self._dialog.destroy()

    def _resolve_group(self) -> str:
        selected = self._widgets["groupDropdown"].get_active_text()
        if selected == _NEW_GROUP_ITEM:
            new_group = self._widgets["newGroupEntry"].get_text()
            return new_group or _DEFAULT_GROUP
        if selected == _PLACEHOLDER_ITEM:
            return _DEFAULT_GROUP
        return selected or _DEFAULT_GROUP

    def _on_cancel_clicked(self, button: Gtk.Button) -> None:
        self._dialog.destroy()

    def _on_dialog_destroy(self, dialog: Gtk.Dialog) -> None:
        if self._parent_window is not None:
            self._parent_window.show()
