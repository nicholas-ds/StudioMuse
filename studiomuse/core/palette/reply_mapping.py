"""Map backend replies to typed palette rows.

Pure logic, no I/O. The demystify mapping pairs each reply entry with the
real palette color of the same name so swatches never show a value the
model invented (review 03 findings 7 and 10), and missing or junk text
fields become empty strings instead of KeyErrors (finding 3).
"""

from typing import Any, Mapping, Sequence

from core.models.color_models import RgbColor
from core.palette.palette_types import (
    MappingEntry,
    PaletteColor,
    PhysicalPaletteDraft,
)


def _text(source: Mapping[str, Any], key: str) -> str:
    """Return the string at ``key``, or "" when missing or not a string."""
    value = source.get(key)
    return value if isinstance(value, str) else ""


class ReplyMapper:
    """Turn backend reply objects into typed palette rows."""

    def map_mappings(
        self,
        mappings: Sequence[Mapping[str, Any]],
        originals: Sequence[PaletteColor],
    ) -> tuple[MappingEntry, ...]:
        """Return one entry per reply mapping, colored from the originals.

        The color of an entry comes from the original palette color whose
        name equals ``gimp_color_name`` (names are "Color 1", "Color 2",
        ... in palette order). Only when no original matches is the
        reply's ``rgb_color`` text parsed, and a color that fails to parse
        becomes None. Missing text fields become "".
        """
        colors_by_name = {original.name: original.color for original in originals}
        return tuple(
            MappingEntry(
                gimp_color_name=_text(mapping, "gimp_color_name"),
                color=self._color_for(mapping, colors_by_name),
                physical_color_name=_text(mapping, "physical_color_name"),
                mixing_suggestions=_text(mapping, "mixing_suggestions"),
            )
            for mapping in mappings
        )

    def map_palette(self, palette: Mapping[str, Any]) -> PhysicalPaletteDraft:
        """Return the draft for a "palette" reply object.

        ``colors`` becomes a tuple of strings and ``additional_notes``
        becomes ``notes``; missing fields fall back to empty values.
        """
        piece_count = palette.get("piece_count")
        if isinstance(piece_count, bool) or not isinstance(piece_count, int):
            piece_count = None
        return PhysicalPaletteDraft(
            name=_text(palette, "set_name"),
            colors=self._color_texts(palette.get("colors")),
            piece_count=piece_count,
            notes=_text(palette, "additional_notes"),
        )

    @staticmethod
    def _color_for(
        mapping: Mapping[str, Any], colors_by_name: Mapping[str, RgbColor]
    ) -> RgbColor | None:
        """Return the original palette color for the row, or a parsed fallback."""
        named = colors_by_name.get(_text(mapping, "gimp_color_name"))
        if named is not None:
            return named
        try:
            return RgbColor.parse(_text(mapping, "rgb_color"))
        except ValueError:
            return None

    @staticmethod
    def _color_texts(colors: Any) -> tuple[str, ...]:
        """Return the string entries of a reply color list as a tuple."""
        if not isinstance(colors, (list, tuple)):
            return ()
        return tuple(color for color in colors if isinstance(color, str))
