"""Parse model reply text into a JSON value. Pure, no I/O."""

import json
from typing import Any

_FENCE_PREFIXES = ("```json", "```")


class ReplyFormatError(ValueError):
    """Raised when a model reply is empty or not valid JSON."""


def _strip_fences(text: str) -> str:
    stripped = text.strip()
    for prefix in _FENCE_PREFIXES:
        if stripped.startswith(prefix):
            stripped = stripped[len(prefix):]
            break
    if stripped.endswith("```"):
        stripped = stripped[:-3]
    return stripped.strip()


class JsonReplyParser:
    """Turns fenced or plain model text into a JSON value."""

    def parse(self, text: str) -> Any:
        """Return the JSON value in `text`.

        Raises ReplyFormatError when the reply is empty or not valid JSON.
        """
        cleaned = _strip_fences(text)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as error:
            preview = cleaned[:80]
            raise ReplyFormatError(
                f"Model reply is not valid JSON: {preview!r}"
            ) from error
