#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Composition root: build the main window shell and every tool notebook.

All UI XML is loaded through ``gui.ui_loader.UILoader`` and each notebook's
XML signals are connected exactly once (review 03 finding 2). A shell
failure propagates to the caller so ``Gtk.main()`` never runs without a
window (review 05 B1); a failure inside one tool replaces only that tab
with an error label so the other tabs still load (review 05 B7: no debug
popups on startup).
"""

import traceback
from pathlib import Path
from typing import Any, Dict, Optional

from core.utils.logging import log_debug, log_error
from gui.ui_loader import UILoader

NOTEBOOK_CATEGORIES: Dict[str, str] = {
    "analysis": "Analysis",
    "structure": "Structure",
    "visionlab": "VisionLab",
    "settings": "Settings",
}


class WindowManager:
    """Own the main window, the stack and one signal handler per notebook."""

    def __init__(self) -> None:
        plugin_dir = Path(__file__).resolve().parent.parent
        self.ui_loader = UILoader(plugin_dir / "ui")
        self.main_builder: Any = None
        self.main_window: Any = None
        self.main_stack: Any = None
        self.notebooks: Dict[str, Any] = {}
        self.tool_handlers: Dict[str, Any] = {}
        self.is_closing: bool = False

    def load_main_ui(self) -> None:
        """Load the shell, connect destroy, load notebooks, show the window.

        Raises on any shell failure so the caller reports it instead of
        running ``Gtk.main()`` with no window (review 05 B1).
        """
        # Same widget ids the old core.utils.ui shell loader returned.
        self.main_builder = self.ui_loader.load_main_window()
        self.main_window = self.main_builder.get_object("mainWindow")
        self.main_stack = self.main_builder.get_object("mainStack")
        self.main_window.connect("destroy", self.on_main_window_destroy)
        self.load_notebooks()
        self.main_window.show_all()

    def load_notebooks(self) -> None:
        """Load one notebook per category into the main stack."""
        for category_id, display_name in NOTEBOOK_CATEGORIES.items():
            try:
                self._load_notebook(category_id, display_name)
            except Exception as error:  # noqa: BLE001 - one bad tool must not hide the others
                log_error(f"Error loading {category_id} notebook:\n{traceback.format_exc()}")
                self._add_failed_tab(category_id, display_name, error)

    def _load_notebook(self, category_id: str, display_name: str) -> None:
        log_debug(f"Loading notebook: {category_id}")
        builder = self.ui_loader.load_notebook(category_id)
        notebook = builder.get_object(f"{category_id}Notebook")
        if notebook is None:
            raise RuntimeError(f"no object named '{category_id}Notebook' in the notebook XML")
        handler = self._build_tool_handler(category_id, builder)
        # Exactly once per builder: XML handlers live on the tool handler,
        # never on this class, so no fallback connect_signals(self) here.
        builder.connect_signals(handler if handler is not None else self)
        self.main_stack.add_titled(notebook, category_id, display_name)
        self.notebooks[category_id] = builder
        if handler is not None:
            self.tool_handlers[category_id] = handler

    def _build_tool_handler(self, category_id: str, builder: Any) -> Optional[Any]:
        """Construct the signal handler for one notebook category."""
        if category_id == "analysis":
            from tools.analysis.colorbitmagic.colorBitMagic import create_color_bit_magic

            color_bit_magic = create_color_bit_magic()
            color_bit_magic.set_builder(builder)
            return color_bit_magic
        if category_id == "structure":
            from tools.structure.proportia import ProportiaUI

            return ProportiaUI(builder)
        if category_id == "settings":
            from core.measure.number_parser import NumberParser
            from core.settings.settings_panel import SettingsPanel
            from core.settings.settings_store import SettingsService, SettingsStore

            return SettingsPanel(
                builder,
                SettingsService(SettingsStore.for_gimp()),
                NumberParser(),
            )
        # visionlab is a placeholder without signal handlers.
        return None

    def _add_failed_tab(self, category_id: str, display_name: str, error: Exception) -> None:
        """Show the failed category as a label tab instead of hiding it."""
        from gi.repository import Gtk

        label = Gtk.Label(label=f"This tool failed to load: {error}", wrap=True)
        self.main_stack.add_titled(label, category_id, display_name)

    def on_main_window_destroy(self, widget: Any) -> None:
        """Clean up tool handlers and quit the GTK main loop exactly once."""
        from gi.repository import Gtk

        if self.is_closing:
            return
        self.is_closing = True
        try:
            for handler in self.tool_handlers.values():
                if hasattr(handler, "cleanup"):
                    handler.cleanup()
        finally:
            self.tool_handlers.clear()
            self.notebooks.clear()
            self.main_builder = None
            self.main_window = None
            self.main_stack = None
            Gtk.main_quit()
