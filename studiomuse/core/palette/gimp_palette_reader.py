"""Read GIMP palettes as typed sRGB colors.

The only module of the palette package that touches ``gi``: Gimp and Babl
are imported inside methods, so pytest can import the module untouched.
Colors are read through the ``R'G'B'A double`` Babl format because
``Gegl.Color.get_rgba`` returns linear-light values, which made every
swatch too dark (review 03 finding 5).
"""

import struct
from typing import Any

from core.models.color_models import RgbColor
from core.palette.palette_types import PaletteColor

_SRGB_FORMAT = "R'G'B'A double"
_DOUBLE_LAYOUT = "<4d"


class GimpPaletteReader:
    """List GIMP palettes and read their colors as sRGB rows."""

    def list_names(self) -> tuple[str, ...]:
        """Return the names of all palettes known to GIMP.

        ``palettes_get_list`` may yield plain name strings or ``Gimp.Palette``
        objects depending on the GIMP build; both are accepted.
        """
        gimp = self._import_gimp()
        return tuple(
            item if isinstance(item, str) else item.get_name()
            for item in gimp.palettes_get_list("")
        )

    def read(self, name: str) -> tuple[PaletteColor, ...]:
        """Return the colors of the palette ``name`` as "Color 1".."Color N".

        Raises LookupError when GIMP has no palette with that name.
        """
        gimp = self._import_gimp()
        babl = self._import_babl()
        palette = gimp.Palette.get_by_name(name)
        if palette is None:
            raise LookupError(f"GIMP has no palette named {name!r}")
        srgb_format = babl.format(_SRGB_FORMAT)
        return tuple(
            PaletteColor(
                f"Color {index}",
                self.decode_srgb_doubles(color.get_bytes(srgb_format).get_data()),
            )
            for index, color in enumerate(palette.get_colors(), start=1)
        )

    @staticmethod
    def decode_srgb_doubles(data: bytes) -> RgbColor:
        """Decode four little-endian doubles (R, G, B, A) as an sRGB color."""
        red, green, blue, _alpha = struct.unpack(_DOUBLE_LAYOUT, data)
        return RgbColor(red, green, blue)

    @staticmethod
    def _import_gimp() -> Any:
        import gi

        gi.require_version("Gimp", "3.0")
        from gi.repository import Gimp

        return Gimp

    @staticmethod
    def _import_babl() -> Any:
        import gi

        gi.require_version("Babl", "0.1")
        from gi.repository import Babl

        return Babl
