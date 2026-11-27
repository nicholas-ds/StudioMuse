from typing import Tuple, Optional
import os

import gi
gi.require_version('Gimp', '3.0')
gi.require_version('Gtk', '3.0')
from gi.repository import Gimp, Gtk, GLib, Gdk

from core.utils.logging import log_info, log_error, log_warning, log_debug, setup_studio_logger

# Replace basic logging setup with StudioMuse logger
logger = setup_studio_logger("proportia")

from core.utils.tools.structure.structure_utilities import scale_by_sqrt2

from core.measure.measurement_store import MeasurementEdits, MeasurementStore
from core.storage.json_file_store import JsonSaveError

from core.utils.ui import (
    connect_signals,
    collect_widgets,
    get_widget_value,
    show_message,
    cleanup_resources,
    load_css_for_plugin,
    DialogBuilder
)

from core.models.measurement_models import Measurement, MeasurementCollection

from tools.structure.measurement_list_view import MeasurementListView

from core.utils.validation import validate_required_field, validate_numeric, validate_and_show_errors

from tools.structure.harmonicMeasure import HarmonicMeasureUI

class ProportiaCalculator:
    """Handles measurement calculations using √2 scaling"""
    
    def calculate_scaled_measurement(self, 
                                    input_value: str, 
                                    unit: str = "cm") -> Tuple[Optional[float], str]:
        """
        Calculate scaled measurement using √2
        
        Args:
            input_value: The input value as string
            unit: The unit string (cm, in, px)
            
        Returns:
            Tuple of (calculated_value, formatted_string)
        """
        try:
            value = float(input_value)
            if value < 0:
                return None, f"Value must be positive"
        except (ValueError, TypeError):
            return None, f"Invalid input: {input_value}"
            
        result = scale_by_sqrt2(value)
        formatted_result = f"{result:.2f} {unit}"
        
        return result, formatted_result

class ProportiaUI:
    """Handles Proportia UI interactions for measurement conversion"""
    
    def __init__(self, builder):
        """Initialize UI with GTK builder"""
        # Initialize CSS using the shared utility
        css_path = os.path.join(os.path.dirname(__file__), "../../ui/structure/proportia.css")
        
        # Define fallback CSS in case the file doesn't exist
        fallback_css = """
        .group-header { 
            background-color: #e0e0e0; 
            padding: 8px; 
            border-radius: 4px 4px 0 0;
        }
        .group-content { 
            background-color: #f5f5f5; 
            border-radius: 0 0 4px 4px;
        }
        .measurement-item { 
            border-bottom: 1px solid #ddd; 
            padding: 5px;
        }
        .measurement-name { font-weight: bold; }
        .measurement-value { color: #333; }
        .measurement-name-edit { 
            background-color: #fff;
            border: 1px solid #3584e4;
            border-radius: 3px;
            padding: 2px 5px;
        }
        """
        
        css_loaded = load_css_for_plugin(css_path, fallback_css)
        logger.info(f"CSS loading result: {css_loaded}")
        
        self.calculator = ProportiaCalculator()
        self.builder = builder
        
        widget_ids = [
            "unitDropdown",
            "measurementValueEntry",
            "addMeasurementButton",
            "generatedDimension",
            "measurementNameEntry",
            "saveDimensionButton",
            "groupDropdownSidebar",
            "newGroupName",
            "measurementGroupBox",
            "startMeasuringButton"
        ]
        self.widgets = collect_widgets(builder, widget_ids)
        
        if self.widgets["unitDropdown"].get_active() == -1:
            self.widgets["unitDropdown"].set_active(0)
        
        self.widgets["newGroupName"].set_visible(False)
        self.widgets["newGroupName"].hide()
        
        self.store = MeasurementStore.for_gimp()
        # Set before any UI method can read it; the idle load replaces this.
        self.collection = MeasurementCollection(name="Imported Measurements")
        self.list_view = MeasurementListView(
            self.widgets["measurementGroupBox"],
            self.on_measurement_renamed,
            self.on_measurement_deleted,
        )
        
        self.harmonic_measure = None
        
        GLib.idle_add(self.verify_entry_visibility)
        GLib.idle_add(self.load_and_display_measurements)
        GLib.idle_add(self.populate_group_dropdown)
        
        custom_handlers = {
            "addMeasurementButton": [("clicked", self.on_calculate_clicked)],
            "measurementValueEntry": [("activate", self.on_calculate_clicked)],
            "saveDimensionButton": [("clicked", self.on_save_dimension_clicked)],
            "groupDropdownSidebar": [("changed", self.on_group_dropdown_changed)],
            "startMeasuringButton": [("clicked", self.on_start_measuring_clicked)]
        }
        connect_signals(self.builder, self, custom_handlers)
    
    def verify_entry_visibility(self):
        """Force verify the entry visibility after UI is loaded"""
        log_debug("Verifying entry visibility...")
        self.widgets["newGroupName"].set_visible(False)
        self.widgets["newGroupName"].hide()
        return False  
    
    def on_group_dropdown_changed(self, combo):
        """Handle dropdown changes"""
        selected = get_widget_value(combo)
        log_debug(f"Dropdown changed to: '{selected}'")
        
        if selected == "+ New Group":
            self.widgets["newGroupName"].set_visible(True)
            self.widgets["newGroupName"].show()
        else:
            self.widgets["newGroupName"].set_visible(False)
            self.widgets["newGroupName"].hide()
    
    def get_selected_unit(self) -> str:
        """Get the selected unit from dropdown"""
        return get_widget_value(self.widgets["unitDropdown"]) or "cm"
        
    def on_calculate_clicked(self, widget):
        """Handle calculation button click or Enter key"""
        input_value = get_widget_value(self.widgets["measurementValueEntry"])
        
        if not input_value:
            self.widgets["generatedDimension"].set_text("Enter a value first")
            self.widgets["measurementValueEntry"].grab_focus()
            return
            
        unit = self.get_selected_unit()
        
        _, formatted_result = self.calculator.calculate_scaled_measurement(input_value, unit)
        
        # Log the calculation
        calc_msg = f"Calculating measurement: {input_value} {unit} -> {formatted_result}"
        log_info(calc_msg)
        
        self.widgets["generatedDimension"].set_text(formatted_result)

    def get_measurements_file_path(self) -> str:
        """Get the measurements file path (harmonicMeasure still calls this)"""
        return str(self.store.path)
    
    def populate_group_dropdown(self):
        """Populate the group dropdown with existing groups"""
        dropdown = self.widgets["groupDropdownSidebar"]
        
        model = dropdown.get_model()
        if model is not None:
            while len(model) > 2:
                model.remove(len(model) - 1)
        
        groups = self.collection.get_groups()
        
        for group in groups:
            dropdown.append_text(group)
        
        if dropdown.get_active() == -1:
            dropdown.set_active(0)
    
    def load_and_display_measurements(self) -> None:
        """Load measurements through the store and rebuild the list UI"""
        self.collection = self.store.load()
        self.list_view.render(self.collection)
    
    def on_save_dimension_clicked(self, button):
        """Handle save dimension button click"""
        name = get_widget_value(self.widgets["measurementNameEntry"])
        value_text = get_widget_value(self.widgets["generatedDimension"])
        
        validations = [
            validate_required_field(name, "Dimension name"),
            validate_required_field(value_text, "Measurement value")
        ]
        
        if not validate_and_show_errors(validations):
            return
        
        is_valid, error_message, value = validate_numeric(
            value_text.split()[0] if ' ' in value_text else value_text,
            "Measurement value",
            min_value=0
        )
        
        if not is_valid:
            log_warning(error_message)
            show_message(error_message, Gtk.MessageType.WARNING)
            return
        
        group = self.get_selected_group()
        unit = self.get_selected_unit()
        
        new_measurement = Measurement(
            name=name,
            value=value,
            group=group,
            unit=unit
        )
        
        self.collection.add_measurement(new_measurement)
        
        if not self._save_collection("Failed to save measurement"):
            return
        
        success_msg = f"Measurement '{name}' saved successfully"
        log_info(success_msg)
        show_message(success_msg, Gtk.MessageType.INFO)
        
        self.widgets["measurementNameEntry"].set_text("")
        self.widgets["measurementValueEntry"].set_text("")
        self.widgets["generatedDimension"].set_text("")
        
        self.load_and_display_measurements()
        self.populate_group_dropdown()
    
    def _save_collection(self, error_message: str) -> bool:
        """Persist the collection through the store; False after showing ``error_message``"""
        try:
            self.store.save(self.collection)
        except JsonSaveError:
            log_error(error_message)
            show_message(error_message, Gtk.MessageType.ERROR)
            return False
        return True
    
    def get_selected_group(self) -> str:
        """Get the selected group or create a new one"""
        selected = get_widget_value(self.widgets["groupDropdownSidebar"])
        
        if selected == "+ New Group":
            new_group = get_widget_value(self.widgets["newGroupName"])
            if new_group:
                return new_group
            else:
                return "Default"
        elif selected and selected != "-- Select Group --":
            return selected
        else:
            return "Default"
    
    def on_measurement_renamed(self, measurement: Measurement, new_name: str) -> None:
        """Apply an inline rename from the list view and persist it"""
        old_name = measurement.name
        self.collection = MeasurementEdits.rename(self.collection, measurement, new_name)

        if not self._save_collection("Failed to save changes"):
            return

        self.list_view.render(self.collection)
        log_info(f"Renamed measurement from '{old_name}' to '{new_name}'")

    def on_measurement_deleted(self, measurement: Measurement) -> None:
        """Apply a delete from the list view and persist it"""
        self.collection = MeasurementEdits.remove(self.collection, measurement)

        if not self._save_collection("Failed to save changes"):
            return

        self.list_view.render(self.collection)
        self.populate_group_dropdown()

    def show_measurement_popup(self, measurement_value=0.0, unit="px", parent_widget=None):
        """Create and display the measurement popup window"""
        try:
            popup_path = os.path.join(
                os.path.dirname(os.path.abspath(__file__)), 
                "../../ui/structure/proportiaPopup.xml"
            )
            
            dialog, builder = DialogBuilder.create_from_file(popup_path, parent_widget.get_toplevel() if parent_widget else None)
            
            if not dialog or not builder:
                logger.error("Failed to create dialog")
                return None, None
            
            ui_handler = HarmonicMeasureUI(builder, dialog, parent_widget, self)
            
            try:
                value_label = builder.get_object("measurementValueLabel")
                if value_label and measurement_value is not None:
                    value_label.set_text(f"{measurement_value:.2f} {unit}")
            except Exception as e:
                logger.error(f"Error setting measurement value: {e}")
            
            DialogBuilder.show_dialog(dialog, builder)
            
            logger.info("Dialog shown successfully")
            return dialog, builder
            
        except Exception as e:
            logger.error(f"Error in show_measurement_popup: {e}")
            return None, None

    def on_start_measuring_clicked(self, button):
        """Handle start measuring button click"""
        log_info("Starting Harmonic Measure tool")
        
        popup_window, builder = self.show_measurement_popup(parent_widget=button)
        
        if popup_window:
            log_info("Harmonic Measure popup window opened successfully")
        else:
            log_error("Failed to open the measurement popup window")

    def cleanup(self):
        """Clean up resources when the plugin is unloaded"""
        cleanup_resources(self)
        log_info("ProportiaUI resources cleaned up", user_visible=False)
