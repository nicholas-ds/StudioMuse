#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import glob
import os
import sys
import traceback

# Get the absolute path to the plugin directory
plugin_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, plugin_dir)  # Add plugin dir to path so core/, tools/ and app/ import as packages

import gi

gi.require_version('Gimp', '3.0')
from gi.repository import Gimp
gi.require_version('GimpUi', '3.0')
from gi.repository import GimpUi
from gi.repository import Gtk, GLib

class StudioMuse(Gimp.PlugIn):
    ## Plugin query definition
    def do_query_procedures(self):
        return ['studio-muse', 'studio-muse-test']  # Add test procedure

    def do_set_i18n(self, procname):
        return False

    ## Plugin create procedure
    def do_create_procedure(self, name):
        if name == 'studio-muse-test':
            # Test procedure that verifies the UI can be built without showing it
            procedure = Gimp.ImageProcedure.new(self, name,
                                                Gimp.PDBProcType.PLUGIN,
                                                self.run_test, None)
            procedure.set_image_types("*")
            procedure.set_menu_label("StudioMuse Test")
            procedure.add_menu_path('<Image>/Extensions/StudioMuse/')
            procedure.set_documentation(
                "StudioMuse self-test",
                "Imports the window manager and builds every notebook UI, "
                "reporting any failure",
                name)
            procedure.set_attribution("StudioMuse", "StudioMuse", "2024")
            return procedure
        else:
            # Regular procedure
            procedure = Gimp.ImageProcedure.new(self, name,
                                                Gimp.PDBProcType.PLUGIN,
                                                self.run, None)
            procedure.set_image_types("*")
            procedure.set_menu_label("StudioMuse Suite")
            procedure.add_menu_path('<Image>/Extensions/StudioMuse/')

            procedure.set_documentation(
                "StudioMuse - Art tools suite",
                "A comprehensive suite of tools for traditional artists",
                name)
            procedure.set_attribution("StudioMuse", "StudioMuse", "2024")
            return procedure

    ## Test procedure: imports the composition root and builds every notebook XML
    def run_test(self, procedure, run_mode, image, drawables, config, run_data):
        failures = []
        try:
            from app.window_manager import WindowManager  # noqa: F401 - import is the check
        except Exception:
            Gimp.message(traceback.format_exc())
            return procedure.new_return_values(Gimp.PDBStatusType.EXECUTION_ERROR, GLib.Error())

        notebook_paths = sorted(glob.glob(os.path.join(plugin_dir, "ui", "*", "*_notebook.xml")))
        if not notebook_paths:
            failures.append(f"no ui/<category>/<category>_notebook.xml files found under {plugin_dir}")

        for xml_path in notebook_paths:
            category = os.path.basename(xml_path).removesuffix("_notebook.xml")
            try:
                builder = Gtk.Builder()
                builder.add_from_file(xml_path)
                if builder.get_object(f"{category}Notebook") is None:
                    failures.append(f"{xml_path}: no object named '{category}Notebook'")
            except Exception as e:
                failures.append(f"{xml_path}: {e}")

        if failures:
            Gimp.message("StudioMuse self-test failures:\n" + "\n".join(failures))
            return procedure.new_return_values(Gimp.PDBStatusType.EXECUTION_ERROR, GLib.Error())

        return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())

    ## Main execution logic
    def run(self, procedure, run_mode, image, drawables, config, run_data):
        if run_mode != Gimp.RunMode.INTERACTIVE:
            return procedure.new_return_values(Gimp.PDBStatusType.CALLING_ERROR, GLib.Error())
        try:
            GimpUi.init("studio-muse")

            # Imported here so a broken tool import surfaces as a procedure error
            # (via the handler below) instead of killing the plugin at query time.
            from app.window_manager import WindowManager

            WindowManager().load_main_ui()
            Gtk.main()
        except Exception:
            Gimp.message(traceback.format_exc())
            return procedure.new_return_values(Gimp.PDBStatusType.EXECUTION_ERROR, GLib.Error())

        return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())


Gimp.main(StudioMuse.__gtype__, sys.argv)
