"""Grouped measurement list: render rows, inline rename, delete confirm.

Owns every widget of the saved-measurements list (review 04 Structure,
"MeasurementListView"). Rename and delete report through the callbacks
given to the constructor; the view never reads or writes files, so the
controller decides what a click means (review 04 bugs 4, 5 and 14).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Callable, List

from core.models.measurement_models import Measurement, MeasurementCollection

if TYPE_CHECKING:  # pragma: no cover - gi only exists inside GIMP
    from gi.repository import Gtk

_EMPTY_TEXT = "No saved measurements found"


def _apply_style_class(widget: Gtk.Widget, css_class: str) -> None:
    widget.get_style_context().add_class(css_class)


class MeasurementListView:
    """Render measurements grouped by group, with inline rename and delete."""

    def __init__(
        self,
        container: Gtk.Box,
        on_rename: Callable[[Measurement, str], None],
        on_delete: Callable[[Measurement], None],
    ) -> None:
        self._container = container
        self._on_rename = on_rename
        self._on_delete = on_delete
        self._collection = MeasurementCollection(name="Imported Measurements")

    def render(self, collection: MeasurementCollection) -> None:
        """Rebuild the grouped list from ``collection``."""
        self._collection = collection
        self._clear_container()
        if not collection.measurements:
            self._add_empty_message()
            return
        for group_name in collection.get_groups():
            items = collection.get_measurements_by_group(group_name)
            self._add_group(group_name, items)
        self._container.show_all()

    def _clear_container(self) -> None:
        for child in self._container.get_children():
            self._container.remove(child)

    def _add_empty_message(self) -> None:
        # Imported here so this module stays importable without gi.
        from gi.repository import Gtk

        label = Gtk.Label(label=_EMPTY_TEXT)
        label.set_halign(Gtk.Align.START)
        label.set_margin_top(10)
        label.show()
        self._container.add(label)

    def _add_group(self, group_name: str, measurements: List[Measurement]) -> None:
        # Imported here so this module stays importable without gi.
        from gi.repository import Gtk

        group_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        group_container.set_margin_bottom(12)

        header = Gtk.Button()
        header.set_relief(Gtk.ReliefStyle.NONE)
        header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        header_box.set_spacing(8)

        expander = Gtk.Expander()
        expander.set_expanded(True)
        expander.set_label("")

        header_label = Gtk.Label(label=group_name)
        header_label.set_halign(Gtk.Align.START)
        header_label.set_hexpand(True)
        header_box.pack_start(header_label, True, True, 0)

        arrow_icon = Gtk.Image.new_from_icon_name("pan-down-symbolic", Gtk.IconSize.MENU)
        header_box.pack_end(arrow_icon, False, False, 0)

        header.add(header_box)
        _apply_style_class(header, "group-header")
        header.connect("clicked", self._on_header_clicked, expander)

        group_container.pack_start(header, False, False, 0)

        content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        content_box.set_margin_start(0)
        content_box.set_margin_end(0)
        content_box.set_margin_top(0)
        content_box.set_margin_bottom(0)
        _apply_style_class(content_box, "group-content")

        expander.add(content_box)
        group_container.pack_start(expander, False, False, 0)

        for i, measurement in enumerate(measurements):
            measurement_box = self._build_item(measurement)
            if i == len(measurements) - 1:
                measurement_box.get_style_context().add_class("last-item")
            content_box.add(measurement_box)

        self._container.add(group_container)

    def _on_header_clicked(self, button, expander: Gtk.Expander) -> None:
        """Toggle the expander when the header is clicked."""
        expanded = expander.get_expanded()
        expander.set_expanded(not expanded)

    def _build_item(self, measurement: Measurement) -> Gtk.Box:
        # Imported here so this module stays importable without gi.
        from gi.repository import Gtk

        item_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        item_box.set_margin_top(0)
        item_box.set_margin_bottom(0)
        _apply_style_class(item_box, "measurement-item")

        name_label = Gtk.Label(label=measurement.name)
        name_label.set_halign(Gtk.Align.START)
        name_label.set_hexpand(True)
        _apply_style_class(name_label, "measurement-name")
        item_box.pack_start(name_label, True, True, 5)

        value_text = f"{measurement.value:.2f} {measurement.unit}"
        value_label = Gtk.Label(label=value_text)
        value_label.set_halign(Gtk.Align.END)
        _apply_style_class(value_label, "measurement-value")

        button_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        button_box.set_spacing(2)

        edit_button = Gtk.Button()
        edit_button.set_relief(Gtk.ReliefStyle.NONE)
        edit_button.set_tooltip_text(f"Edit {measurement.name}")
        edit_icon = Gtk.Image.new_from_icon_name("document-edit-symbolic", Gtk.IconSize.SMALL_TOOLBAR)
        edit_button.add(edit_icon)
        edit_button.connect("clicked", self._on_edit_clicked, measurement)

        delete_button = Gtk.Button()
        delete_button.set_relief(Gtk.ReliefStyle.NONE)
        delete_button.set_tooltip_text(f"Delete {measurement.name}")
        delete_icon = Gtk.Image.new_from_icon_name("edit-delete-symbolic", Gtk.IconSize.SMALL_TOOLBAR)
        delete_button.add(delete_icon)
        delete_button.connect("clicked", self._on_delete_clicked, measurement)

        button_box.pack_start(edit_button, False, False, 0)
        button_box.pack_start(delete_button, False, False, 0)

        item_box.pack_end(button_box, False, False, 5)
        item_box.pack_end(value_label, False, False, 5)

        return item_box

    def _on_edit_clicked(self, button, measurement: Measurement) -> None:
        """Swap the name label for an entry with save and cancel buttons."""
        # Imported here so this module stays importable without gi.
        from gi.repository import Gtk

        item_box = button.get_parent().get_parent()

        name_label = item_box.get_children()[0]
        entry = Gtk.Entry()
        entry.set_text(measurement.name)
        entry.set_has_frame(False)
        _apply_style_class(entry, "measurement-name-edit")

        item_box.remove(name_label)
        item_box.pack_start(entry, True, True, 5)
        item_box.reorder_child(entry, 0)

        button_box = button.get_parent()
        button_box.remove(button)

        save_button = Gtk.Button()
        save_button.set_relief(Gtk.ReliefStyle.NONE)
        save_button.set_tooltip_text("Save changes")
        save_icon = Gtk.Image.new_from_icon_name("document-save-symbolic", Gtk.IconSize.SMALL_TOOLBAR)
        save_button.add(save_icon)
        save_button.connect("clicked", self._on_save_edit, measurement, entry)

        cancel_button = Gtk.Button()
        cancel_button.set_relief(Gtk.ReliefStyle.NONE)
        cancel_button.set_tooltip_text("Cancel editing")
        cancel_icon = Gtk.Image.new_from_icon_name("window-close-symbolic", Gtk.IconSize.SMALL_TOOLBAR)
        cancel_button.add(cancel_icon)
        cancel_button.connect("clicked", self._on_cancel_edit, measurement, item_box)

        button_box.pack_start(save_button, False, False, 0)
        button_box.pack_start(cancel_button, False, False, 0)

        item_box.show_all()
        entry.grab_focus()
        entry.connect("activate", self._on_save_edit, measurement, entry)

    def _on_save_edit(self, widget, measurement: Measurement, entry) -> None:
        """Report the new name, or rebuild the row when nothing changed."""
        new_name = entry.get_text().strip()
        if new_name and new_name != measurement.name:
            self._on_rename(measurement, new_name)
        else:
            self.render(self._collection)

    def _on_cancel_edit(self, widget, measurement: Measurement, item_box) -> None:
        """Rebuild the row from the last rendered collection."""
        self.render(self._collection)

    def _on_delete_clicked(self, button, measurement: Measurement) -> None:
        """Ask for confirmation, then report the clicked measurement."""
        # Imported here so this module stays importable without gi.
        from gi.repository import Gtk

        dialog = Gtk.MessageDialog(
            transient_for=None,
            flags=0,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text=f"Delete measurement '{measurement.name}'?",
        )
        response = dialog.run()
        dialog.destroy()

        if response == Gtk.ResponseType.YES:
            self._on_delete(measurement)
