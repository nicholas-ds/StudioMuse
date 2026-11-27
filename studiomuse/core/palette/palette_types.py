"""Typed palette data for the ColorBitMagic tool.

Pure frozen dataclasses: no GIMP, GTK, file I/O or ``gi`` imports here,
so the module loads under plain pytest (review 03, "Pure types").
"""

from dataclasses import dataclass

from core.models.color_models import RgbColor


@dataclass(frozen=True)
class PaletteColor:
    """One entry read from a GIMP palette."""

    name: str
    color: RgbColor


@dataclass(frozen=True)
class MappingEntry:
    """One row of the demystify result.

    ``color`` is the sRGB color shown for the row: the real palette color
    when one matches ``gimp_color_name``, else the color parsed from the
    model reply, else None (review 03 findings 7 and 10).
    """

    gimp_color_name: str
    color: RgbColor | None
    physical_color_name: str
    mixing_suggestions: str


@dataclass(frozen=True)
class PhysicalPaletteDraft:
    """One generated physical palette before it is saved."""

    name: str
    colors: tuple[str, ...]
    piece_count: int | None
    notes: str
