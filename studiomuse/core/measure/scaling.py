"""
Pure sqrt(2) scaling for user measurements.

Behavior copied from ProportiaCalculator.calculate_scaled_measurement
and structure_utilities.scale_by_sqrt2, without any gi dependency.
"""

from dataclasses import dataclass
import math

from core.measure.number_parser import NumberParser

SQRT_2 = math.sqrt(2)


@dataclass(frozen=True)
class ScaleResult:
    """A scaled value with its unit; `value` keeps full precision."""

    value: float
    unit: str

    def display_text(self) -> str:
        """Format the value to two decimals followed by the unit."""
        return f"{self.value:.2f} {self.unit}"


class ScalingCalculator:
    """Scales a user-entered measurement by sqrt(2)."""

    def __init__(self, parser: NumberParser) -> None:
        self._parser = parser

    def scale_by_sqrt2(self, raw_text: str, unit: str) -> ScaleResult:
        """
        Parse `raw_text` (minimum 0) and multiply it by sqrt(2).

        Raises NumberParseError for empty, non-numeric, non-finite or
        negative input.
        """
        value = self._parser.parse(raw_text, minimum=0)
        return ScaleResult(value=value * SQRT_2, unit=unit)
