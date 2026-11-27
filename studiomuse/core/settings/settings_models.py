"""Canvas settings value object.

Pure data with guarded (de)serialization; the stored unit text is
parsed through the shared Unit catalog, and anything unreadable
falls back to defaults instead of raising.
"""

import math
from dataclasses import dataclass
from typing import Any

from core.measure.units import Unit

_DEFAULT_WIDTH = 800.0
_DEFAULT_HEIGHT = 600.0


@dataclass(frozen=True)
class CanvasSettings:
    """Canvas dimensions and the unit they are expressed in."""

    width: float
    height: float
    unit: Unit

    @classmethod
    def default(cls) -> "CanvasSettings":
        """Return the default 800 x 600 cm settings."""
        return cls(width=_DEFAULT_WIDTH, height=_DEFAULT_HEIGHT, unit=Unit.CM)

    def is_valid(self) -> bool:
        """True when both dimensions are finite and positive and the unit is a Unit."""
        return (
            isinstance(self.width, (int, float))
            and isinstance(self.height, (int, float))
            and math.isfinite(self.width)
            and math.isfinite(self.height)
            and self.width > 0
            and self.height > 0
            and isinstance(self.unit, Unit)
        )

    def to_dict(self) -> dict:
        """Return the JSON-ready representation."""
        return {
            "width": self.width,
            "height": self.height,
            "unit": self.unit.value,
        }

    @classmethod
    def from_dict(cls, data: Any) -> "CanvasSettings":
        """Build settings from stored JSON; unreadable data gives default()."""
        try:
            if not isinstance(data, dict):
                return cls.default()
            settings = cls(
                width=float(data["width"]),
                height=float(data["height"]),
                unit=Unit.parse(str(data["unit"])),
            )
        except (KeyError, TypeError, ValueError):
            return cls.default()
        return settings if settings.is_valid() else cls.default()
