"""Pure display data for one demystify result row.

Splits row data away from widget building (review 03, "GTK-only logic"):
the demystify view renders a ``SwatchRow``, tests check the data. No
``gi`` imports here, so the module loads under plain pytest.
"""

from __future__ import annotations

from dataclasses import dataclass

from core.models.color_models import RgbColor
from core.palette.palette_types import MappingEntry

_MID_GREY = (0.5, 0.5, 0.5)


@dataclass(frozen=True)
class SwatchRow:
    """One row shown in the demystify result list."""

    title: str
    subtitle: str
    details: str
    fill: RgbColor | None

    @classmethod
    def from_entry(cls, entry: MappingEntry) -> "SwatchRow":
        """Map one demystify result entry to its display row."""
        return cls(
            title=entry.gimp_color_name,
            subtitle=entry.physical_color_name,
            details=entry.mixing_suggestions,
            fill=entry.color,
        )

    def fill_rgb(self) -> tuple[float, float, float]:
        """Return the row color for drawing, or mid grey when there is none."""
        if self.fill is None:
            return _MID_GREY
        return (self.fill.r, self.fill.g, self.fill.b)
