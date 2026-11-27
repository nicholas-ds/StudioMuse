"""Apply plugin CSS to the default screen, once per path.

Merges ``load_css`` and ``load_css_for_plugin`` from ``core.utils.ui``
(review 03, Structure "Split of core/utils/ui.py"): one loader, no
fallback-file writing, and the instance remembers loaded paths so the same
CSS is never applied twice on a refresh.
"""

from __future__ import annotations

from pathlib import Path


class CssLoader:
    """Load a CSS file into the default screen at application priority."""

    def __init__(self) -> None:
        self._loaded: set[str] = set()

    def load(self, css_path: Path) -> None:
        """Apply ``css_path`` once; later calls for the same path are no-ops.

        Raises FileNotFoundError naming the path when the file is missing;
        GTK errors from the provider or the screen propagate.
        """
        key = str(css_path)
        if key in self._loaded:
            return
        if not Path(css_path).is_file():
            raise FileNotFoundError(f"CSS file not found: {css_path}")
        # Imported here so this module stays importable without gi.
        from gi.repository import Gdk, Gtk

        provider = Gtk.CssProvider()
        provider.load_from_path(key)
        screen = Gdk.Screen.get_default()
        style_context = Gtk.StyleContext()
        style_context.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self._loaded.add(key)
