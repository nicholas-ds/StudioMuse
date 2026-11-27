"""HTTP client for the StudioMuse backend.

Speaks the contract in ``docs/api-contract.md``: UTF-8 JSON in both
directions and a ``{"detail": ...}`` body on every non-2xx reply. Every
failure raises :class:`BackendError` with a message meant to be shown to
the user (review 02 M1/M2/L5, review 01 bug 12).
"""

import json
import socket
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from typing import Any

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
BASE_URL_ENV_VAR = "STUDIOMUSE_API_URL"
START_BACKEND_HINT = "Start it with: cd backend && uvicorn api:app"
INVALID_REPLY_MESSAGE = "Backend sent an invalid reply"

HEALTH_TIMEOUT_SECONDS = 3.0
LLM_TIMEOUT_SECONDS = 180.0


class BackendError(Exception):
    """A backend call failed; the message is safe to show to the user."""


def _detail_text(item: Any) -> str:
    """Render one ``detail`` list entry as text, preferring FastAPI's ``msg``."""
    if isinstance(item, Mapping):
        return str(item.get("msg", item))
    return str(item)


class HttpJsonTransport:
    """Send and receive UTF-8 JSON, mapping every failure to BackendError."""

    def __init__(
        self, base_url: str, urlopen: Callable[..., Any] = urllib.request.urlopen
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._urlopen = urlopen

    @classmethod
    def from_environment(cls, environ: Mapping[str, str]) -> "HttpJsonTransport":
        """Take the base URL from ``STUDIOMUSE_API_URL`` or the default."""
        return cls(environ.get(BASE_URL_ENV_VAR) or DEFAULT_BASE_URL)

    def get(self, path: str, timeout: float) -> Any:
        return self._exchange(path, body=None, timeout=timeout)

    def post(self, path: str, body: Mapping[str, Any], timeout: float) -> Any:
        return self._exchange(path, body=body, timeout=timeout)

    def _exchange(self, path: str, body: Mapping[str, Any] | None, timeout: float) -> Any:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            self._url_for(path),
            data=payload,
            headers={} if payload is None else {"Content-Type": "application/json"},
            method="GET" if payload is None else "POST",
        )
        try:
            with self._urlopen(request, timeout=timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as error:
            raise BackendError(f"Backend error {error.code}: {self._detail_of(error)}") from error
        except (socket.timeout, TimeoutError) as error:
            raise BackendError(f"The backend did not answer within {timeout:g} seconds") from error
        except (urllib.error.URLError, ConnectionError) as error:
            raise BackendError(
                f"Cannot reach the StudioMuse backend at {self.base_url}. {START_BACKEND_HINT}"
            ) from error
        return self._decode(raw)

    def _url_for(self, path: str) -> str:
        return f"{self.base_url}/{path.lstrip('/')}"

    @staticmethod
    def _decode(raw: bytes) -> Any:
        try:
            return json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise BackendError(INVALID_REPLY_MESSAGE) from error

    @staticmethod
    def _detail_of(error: urllib.error.HTTPError) -> str:
        """Extract the human readable ``detail`` from an error body."""
        try:
            payload = json.loads(error.read().decode("utf-8"))
        except (AttributeError, OSError, json.JSONDecodeError, UnicodeDecodeError):
            return str(error.reason)
        if not isinstance(payload, Mapping):
            return str(error.reason)
        detail = payload.get("detail")
        if isinstance(detail, list) and detail:
            return "; ".join(_detail_text(item) for item in detail)
        if detail:
            return str(detail)
        return str(error.reason)


def _palette_colors(colors: Sequence[tuple[float, float, float]]) -> dict[str, dict[str, float]]:
    """Name sRGB 0..1 triples ``Color 1``.. and add full alpha, per the contract."""
    return {
        f"Color {index}": {"R": red, "G": green, "B": blue, "A": 1.0}
        for index, (red, green, blue) in enumerate(colors, start=1)
    }


class BackendAPIClient:
    """The plugin's high-level calls on the backend contract."""

    def __init__(self, transport: HttpJsonTransport) -> None:
        self._transport = transport

    def health(self) -> dict:
        """Return the ``/health`` body."""
        reply = self._transport.get("/health", timeout=HEALTH_TIMEOUT_SECONDS)
        if not isinstance(reply, dict):
            raise BackendError(INVALID_REPLY_MESSAGE)
        return reply

    def demystify(
        self,
        colors: Sequence[tuple[float, float, float]],
        physical_names: Sequence[str],
        provider: str = "gemini",
        temperature: float = 0.7,
    ) -> list[dict]:
        """Map GIMP palette colors to physical palette color names."""
        if not colors or not physical_names:
            raise BackendError(
                "Demystify needs at least one palette color and one physical palette name."
            )
        payload = {
            "gimp_palette_colors": _palette_colors(colors),
            "physical_palette_data": list(physical_names),
            "llm_provider": provider,
            "temperature": temperature,
        }
        reply = self._transport.post("/palette/demystify", payload, timeout=LLM_TIMEOUT_SECONDS)
        mappings = reply.get("mappings") if isinstance(reply, dict) else None
        if not isinstance(mappings, list):
            raise BackendError(INVALID_REPLY_MESSAGE)
        return mappings

    def create_physical_palette(
        self, entry_text: str, provider: str = "perplexity", temperature: float = 0.7
    ) -> dict:
        """Build a physical palette from free text such as a paint set name."""
        if not entry_text.strip():
            raise BackendError("Enter the text describing the palette set first.")
        payload = {
            "entry_text": entry_text,
            "llm_provider": provider,
            "temperature": temperature,
        }
        reply = self._transport.post("/palette/create", payload, timeout=LLM_TIMEOUT_SECONDS)
        palette = reply.get("palette") if isinstance(reply, dict) else None
        if not isinstance(palette, dict):
            raise BackendError(INVALID_REPLY_MESSAGE)
        return palette
