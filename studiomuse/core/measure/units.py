"""
The single unit catalog shared by every tool.

One enum, one set of values and labels, so the settings tab, the
structure dropdown and any future conversion agree on names
(review 04 bug 12).
"""

from enum import Enum
from typing import Dict

_LABELS: Dict["Unit", str] = {}
_LEGACY_NAMES = {"inches", "inch"}


class Unit(Enum):
    """Every unit the plug-in knows, stored by its short value."""

    CM = "cm"
    INCH = "in"
    PIXEL = "px"

    @property
    def label(self) -> str:
        """Human-readable name shown in dropdowns."""
        return _LABELS[self]

    @classmethod
    def parse(cls, text: str) -> "Unit":
        """
        Return the unit for a stored value, a label or a legacy name.

        Accepts the values ("cm", "in", "px"), the labels
        ("cm", "inches", "pixels") and the legacy names
        ("inches", "inch"). Anything else raises ValueError.
        """
        for unit in cls:
            if text == unit.value or text == unit.label:
                return unit
        if text in _LEGACY_NAMES:
            return cls.INCH
        raise ValueError(f"unknown unit: {text!r}")


_LABELS.update({Unit.CM: "cm", Unit.INCH: "inches", Unit.PIXEL: "pixels"})
