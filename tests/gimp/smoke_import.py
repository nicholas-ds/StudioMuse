"""Run with GIMP's bundled Python: imports every plugin module and builds every notebook XML.

Usage: "<GIMP>/bin/python.exe" tests/gimp/smoke_import.py
"""
import importlib
import pathlib
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gimp", "3.0")
gi.require_version("Gegl", "0.4")
from gi.repository import Gtk  # noqa: E402

PLUGIN_ROOT = pathlib.Path(__file__).resolve().parents[2] / "studiomuse"
sys.path.insert(0, str(PLUGIN_ROOT))

failures = []
for path in sorted(PLUGIN_ROOT.rglob("*.py")):
    relative = path.relative_to(PLUGIN_ROOT)
    if relative.parts[0] in {"docs", "vendored"} or relative.name == "studiomuse.py" or relative.name.startswith("install"):
        continue
    module_name = ".".join(relative.with_suffix("").parts).removesuffix(".__init__")
    try:
        importlib.import_module(module_name)
    except Exception as error:  # noqa: BLE001
        failures.append(f"import {module_name}: {error!r}")

for xml_path in sorted((PLUGIN_ROOT / "ui").rglob("*.xml")):
    try:
        Gtk.Builder().add_from_file(str(xml_path))
    except Exception as error:  # noqa: BLE001
        failures.append(f"builder {xml_path.name}: {error!r}")

print("\n".join(failures) if failures else "SMOKE OK")
sys.exit(1 if failures else 0)
