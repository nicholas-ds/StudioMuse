"""Pure sRGB color model shared by palette and color tools.

No ``gi`` imports: this module must load under plain pytest.
"""
import re
from dataclasses import dataclass


class ColorParseError(ValueError):
    """Raised when color text cannot be parsed."""


_FUNCTION_CALL = re.compile(r"^rgba?\(\s*([^()]+)\)$", re.IGNORECASE)
_LUMINANCE_WEIGHTS = (0.2126, 0.7152, 0.0722)


def _clamp01(value: float) -> float:
    """Clamp a channel value to 0..1."""
    return max(0.0, min(1.0, value))


def _encode_srgb(linear: float) -> float:
    """Convert one linear-light channel to sRGB (standard transfer function)."""
    if linear <= 0.0031308:
        return linear * 12.92
    return 1.055 * (linear ** (1.0 / 2.4)) - 0.055


def _decode_srgb(srgb: float) -> float:
    """Convert one sRGB channel to linear light (inverse transfer function)."""
    if srgb <= 0.04045:
        return srgb / 12.92
    return ((srgb + 0.055) / 1.055) ** 2.4


def _hex_byte(value: float) -> str:
    return f"{round(_clamp01(value) * 255):02x}"


@dataclass(frozen=True)
class RgbColor:
    """One sRGB color with channels in 0..1."""

    r: float
    g: float
    b: float

    @classmethod
    def from_linear(cls, r: float, g: float, b: float) -> "RgbColor":
        """Build an sRGB color from linear-light channels (input clamped to 0..1)."""
        return cls(
            _encode_srgb(_clamp01(r)),
            _encode_srgb(_clamp01(g)),
            _encode_srgb(_clamp01(b)),
        )

    @classmethod
    def parse(cls, text: str) -> "RgbColor":
        """Parse "rgb(a, b, c)", "rgba(a, b, c, d)" or "#rrggbb"/"#rgb" text.

        Channel values above 1.0 are treated as 0..255 ints and divided by 255.
        Anything else raises ColorParseError.
        """
        if not isinstance(text, str):
            raise ColorParseError(
                f"Color text must be a string, got {type(text).__name__}"
            )
        trimmed = text.strip()
        if trimmed.startswith("#"):
            return cls._parse_hex(trimmed)
        match = _FUNCTION_CALL.match(trimmed)
        if match:
            return cls._parse_channels(match.group(1))
        raise ColorParseError(f"Unrecognized color text: {text!r}")

    def to_hex(self) -> str:
        """Return lowercase "#rrggbb", rounding and clamping each channel."""
        return f"#{_hex_byte(self.r)}{_hex_byte(self.g)}{_hex_byte(self.b)}"

    def readable_text_color(self) -> str:
        """Return "#000000" or "#ffffff", whichever reads better on this color."""
        return "#000000" if self._relative_luminance() > 0.5 else "#ffffff"

    def _relative_luminance(self) -> float:
        """Return the WCAG relative luminance of this color."""
        return sum(
            weight * _decode_srgb(_clamp01(channel))
            for weight, channel in zip(_LUMINANCE_WEIGHTS, (self.r, self.g, self.b))
        )

    @classmethod
    def _parse_hex(cls, text: str) -> "RgbColor":
        body = text[1:]
        try:
            if len(body) == 6:
                return cls._from_255(
                    int(body[0:2], 16), int(body[2:4], 16), int(body[4:6], 16)
                )
            if len(body) == 3:
                return cls._from_255(*(int(char * 2, 16) for char in body))
        except ValueError:
            pass
        raise ColorParseError(f"Unrecognized hex color text: {text!r}")

    @classmethod
    def _parse_channels(cls, arguments: str) -> "RgbColor":
        parts = [part.strip() for part in arguments.split(",")]
        if len(parts) not in (3, 4):
            raise ColorParseError(f"Expected 3 or 4 channels in color text: {arguments!r}")
        try:
            values = tuple(float(part) for part in parts[:3])
        except ValueError:
            raise ColorParseError(f"Channels are not numbers in color text: {arguments!r}")
        if any(value > 1.0 for value in values):
            values = tuple(value / 255.0 for value in values)
        return cls(_clamp01(values[0]), _clamp01(values[1]), _clamp01(values[2]))

    @classmethod
    def _from_255(cls, r: int, g: int, b: int) -> "RgbColor":
        return cls(r / 255.0, g / 255.0, b / 255.0)
