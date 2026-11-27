"""
Pure parsing of user-entered numbers.

Single place where decimal text typed by a user becomes a float.
Accepts a decimal point or one decimal comma and rejects anything
that is not a plain finite number (empty text, units, nan, inf).
"""

import math


class NumberParseError(ValueError):
    """Raised when text cannot be parsed as a plain finite number."""


class NumberParser:
    """Turns user decimal text into a float within an optional range."""

    def parse(
        self,
        text: str,
        minimum: float | None = None,
        maximum: float | None = None,
    ) -> float:
        """
        Parse `text` to a float, optionally clamped to [minimum, maximum].

        Raises NumberParseError with a short user-facing message when the
        text is empty, non-numeric, carries trailing units, or is not
        finite (nan, inf, -inf), or falls outside the range.
        """
        normalized = self._normalize(text)
        try:
            value = float(normalized)
        except ValueError:
            raise NumberParseError("Enter a number") from None
        if not math.isfinite(value):
            raise NumberParseError("Enter a number")
        if minimum is not None and value < minimum:
            raise NumberParseError(f"Must be at least {minimum:g}")
        if maximum is not None and value > maximum:
            raise NumberParseError(f"Must not exceed {maximum:g}")
        return value

    @staticmethod
    def _normalize(text: str) -> str:
        """Strip whitespace and allow one decimal comma as the point."""
        if not isinstance(text, str):
            return ""
        cleaned = text.strip()
        if cleaned.count(",") == 1 and "." not in cleaned:
            cleaned = cleaned.replace(",", ".")
        return cleaned
