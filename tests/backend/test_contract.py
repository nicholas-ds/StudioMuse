"""Contract tests: the plugin's BackendAPIClient against the real backend app.

Proves the plugin payload validates against the backend schemas and that the
backend reply shape satisfies the plugin client, without any network.
"""

import io
import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient

from api import create_app
from core.utils.api_client import DEFAULT_BASE_URL, BackendAPIClient, HttpJsonTransport
from llm.llm_types import LLMResult
from llm.provider_registry import ProviderDescriptor, ProviderRegistry

_DEMYSTIFY_REPLY = json.dumps(
    [
        {
            "gimp_color_name": "Color 1",
            "rgb_color": "rgb(0.5, 0.2, 0.1)",
            "physical_color_name": "Ultramarine",
            "mixing_suggestions": "straight from the tube",
        }
    ]
)

_CREATE_REPLY = json.dumps(
    {
        "set_name": "Mont Marte 52 Piece Oil Pastel Kit",
        "colors": ["Cadmium Orange", "Crimson"],
        "piece_count": "52",
        "additional_notes": "",
    }
)


class StubLLM:
    """Returns the canned reply handed to it by the registry factory."""

    def __init__(self, provider: str, reply: str) -> None:
        self.provider = provider
        self.reply = reply

    def complete(self, prompt: str) -> LLMResult:
        return LLMResult(text=self.reply, provider=self.provider)


class _StubReply:
    """The read()-and-close object urlopen's caller expects."""

    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "_StubReply":
        return self

    def __exit__(self, *args: Any) -> None:
        return None


def _forward_to_test_client(client: TestClient) -> Callable[..., Any]:
    """Build a urlopen that serves the urllib Request from the TestClient."""

    def urlopen(request: urllib.request.Request, timeout: float | None = None) -> Any:
        path = urllib.parse.urlsplit(request.full_url).path
        response = client.request(
            request.get_method(),
            path,
            content=request.data,
            headers=dict(request.header_items()),
        )
        if response.status_code >= 400:
            raise urllib.error.HTTPError(
                request.full_url,
                response.status_code,
                response.reason,
                response.headers,
                io.BytesIO(response.content),
            )
        return _StubReply(response.content)

    return urlopen


def _plugin_client() -> BackendAPIClient:
    registry = ProviderRegistry(
        {
            "gemini": (
                ProviderDescriptor("gemini", "Google Gemini"),
                lambda temperature: StubLLM("gemini", _DEMYSTIFY_REPLY),
            ),
            "perplexity": (
                ProviderDescriptor("perplexity", "Perplexity Sonar"),
                lambda temperature: StubLLM("perplexity", _CREATE_REPLY),
            ),
        }
    )
    app = create_app(registry)
    transport = HttpJsonTransport(
        DEFAULT_BASE_URL, urlopen=_forward_to_test_client(TestClient(app))
    )
    return BackendAPIClient(transport)


def test_plugin_client_demystify_round_trips_through_backend():
    mappings = _plugin_client().demystify([(0.5, 0.2, 0.1)], ["Ultramarine"])

    assert mappings == [
        {
            "gimp_color_name": "Color 1",
            "rgb_color": "rgb(0.5, 0.2, 0.1)",
            "physical_color_name": "Ultramarine",
            "mixing_suggestions": "straight from the tube",
        }
    ]


def test_plugin_client_create_round_trips_through_backend():
    palette = _plugin_client().create_physical_palette("Mont Marte 52")

    assert palette == {
        "set_name": "Mont Marte 52 Piece Oil Pastel Kit",
        "colors": ["Cadmium Orange", "Crimson"],
        "piece_count": 52,
        "additional_notes": "",
    }
