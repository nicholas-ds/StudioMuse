"""Collect widgets from a Gtk.Builder with a clear failure mode.

Replaces ``collect_widgets`` from ``core.utils.ui`` (review 03 finding 18):
a missing widget ID raises instead of silently storing ``None``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Sequence

if TYPE_CHECKING:  # pragma: no cover - gi only exists inside GIMP
    from gi.repository import Gtk


class MissingWidgetError(LookupError):
    """One or more requested widget IDs are absent from the builder."""


class WidgetRegistry:
    """Collect builder widgets by ID, failing loudly on missing ones."""

    def collect(self, builder: Gtk.Builder, ids: Sequence[str]) -> dict[str, Any]:
        """Return ``{id: widget}`` for every id present in ``builder``.

        Raises MissingWidgetError naming every missing id when any lookup
        comes back empty.
        """
        widgets: dict[str, Any] = {
            widget_id: builder.get_object(widget_id) for widget_id in ids
        }
        missing = [widget_id for widget_id, widget in widgets.items() if widget is None]
        if missing:
            raise MissingWidgetError(
                "Widgets missing from the builder: " + ", ".join(missing)
            )
        return widgets
