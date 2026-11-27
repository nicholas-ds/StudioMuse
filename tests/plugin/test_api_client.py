"""Tests for the plugin backend HTTP client, using a fake urlopen (no network)."""

import io
import json
import socket
import urllib.error
import urllib.request

import pytest

from core.utils.api_client import BackendAPIClient, BackendError, HttpJsonTransport

BASE_URL = "http://backend.test:1234"

MAPPINGS = [
    {
        "gimp_color_name": "Color 1",
        "rgb_color": "rgb(0.5, 0.2, 0.1)",
        "physical_color_name": "Burnt Sienna",
        "mixing_suggestions": "warm ochre",
    }
]
DEMYSTIFY_REPLY = json.dumps({"provider": "gemini", "mappings": MAPPINGS}).encode("utf-8")


class ReplayedResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def __enter__(self) -> "ReplayedResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self._body


class ReplayingOpener:
    """Fake ``urlopen`` that records calls and replays one canned result."""

    def __init__(self, result: bytes | BaseException) -> None:
        self.calls: list[tuple[urllib.request.Request, float]] = []
        self._result = result

    def __call__(self, request: urllib.request.Request, timeout: float) -> ReplayedResponse:
        self.calls.append((request, timeout))
        if isinstance(self._result, BaseException):
            raise self._result
        return ReplayedResponse(self._result)

    def url(self) -> str:
        return self.calls[-1][0].get_full_url()

    def method(self) -> str:
        return self.calls[-1][0].get_method()

    def timeout(self) -> float:
        return self.calls[-1][1]

    def content_type(self) -> str | None:
        return self.calls[-1][0].get_header("Content-type")

    def body(self) -> dict:
        return json.loads(self.calls[-1][0].data.decode("utf-8"))


def make_client(result: bytes | BaseException) -> tuple[BackendAPIClient, ReplayingOpener]:
    opener = ReplayingOpener(result)
    return BackendAPIClient(HttpJsonTransport(BASE_URL, urlopen=opener)), opener


def make_transport(result: bytes | BaseException) -> HttpJsonTransport:
    return HttpJsonTransport(BASE_URL, urlopen=ReplayingOpener(result))


def http_error(code: int, body: bytes, reason: str = "Bad Gateway") -> urllib.error.HTTPError:
    return urllib.error.HTTPError(BASE_URL, code, reason, {}, io.BytesIO(body))


class TestFromEnvironment:
    def test_default_base_url_without_env_var(self):
        assert HttpJsonTransport.from_environment({}).base_url == "http://127.0.0.1:8000"

    def test_env_var_overrides_and_loses_trailing_slash(self):
        transport = HttpJsonTransport.from_environment({"STUDIOMUSE_API_URL": "http://h:9/"})
        assert transport.base_url == "http://h:9"


class TestDemystify:
    def test_sends_contract_payload_and_returns_mappings(self):
        client, opener = make_client(DEMYSTIFY_REPLY)

        mappings = client.demystify(
            [(0.5, 0.2, 0.1), (1.0, 0.0, 0.0)], ["Ultramarine", "Burnt Sienna"]
        )

        assert opener.url() == BASE_URL + "/palette/demystify"
        assert opener.method() == "POST"
        assert opener.timeout() == 180.0
        assert opener.content_type() == "application/json"
        assert opener.body() == {
            "gimp_palette_colors": {
                "Color 1": {"R": 0.5, "G": 0.2, "B": 0.1, "A": 1.0},
                "Color 2": {"R": 1.0, "G": 0.0, "B": 0.0, "A": 1.0},
            },
            "physical_palette_data": ["Ultramarine", "Burnt Sienna"],
            "llm_provider": "gemini",
            "temperature": 0.7,
        }
        assert mappings == MAPPINGS

    def test_empty_colors_raises_before_any_request(self):
        client, opener = make_client(DEMYSTIFY_REPLY)

        with pytest.raises(BackendError):
            client.demystify([], ["Ultramarine"])

        assert opener.calls == []

    def test_empty_physical_names_raises_before_any_request(self):
        client, opener = make_client(DEMYSTIFY_REPLY)

        with pytest.raises(BackendError):
            client.demystify([(0.5, 0.2, 0.1)], [])

        assert opener.calls == []

    @pytest.mark.parametrize("reply", [b"{}", b"[]", b'{"other": 1}'])
    def test_reply_without_mappings_is_an_invalid_reply(self, reply):
        client, _ = make_client(reply)

        with pytest.raises(BackendError, match="invalid reply"):
            client.demystify([(0.5, 0.2, 0.1)], ["Ultramarine"])


class TestCreatePhysicalPalette:
    def test_sends_contract_payload_and_returns_palette(self):
        palette = {
            "set_name": "Mont Marte 52",
            "colors": ["Titanium White"],
            "piece_count": 52,
            "additional_notes": "",
        }
        client, opener = make_client(
            json.dumps({"provider": "perplexity", "palette": palette}).encode("utf-8")
        )

        result = client.create_physical_palette("Mont Marte 52 Piece Oil Pastel Kit")

        assert opener.url() == BASE_URL + "/palette/create"
        assert opener.method() == "POST"
        assert opener.timeout() == 180.0
        assert opener.body() == {
            "entry_text": "Mont Marte 52 Piece Oil Pastel Kit",
            "llm_provider": "perplexity",
            "temperature": 0.7,
        }
        assert result == palette

    def test_blank_entry_text_raises_before_any_request(self):
        client, opener = make_client(b"{}")

        with pytest.raises(BackendError):
            client.create_physical_palette("   ")

        assert opener.calls == []

    def test_reply_without_palette_is_an_invalid_reply(self):
        client, _ = make_client(b'{"success": true}')

        with pytest.raises(BackendError, match="invalid reply"):
            client.create_physical_palette("oil pastel kit")


class TestHealth:
    def test_gets_health_with_three_second_timeout(self):
        client, opener = make_client(b'{"status": "ok", "providers": []}')

        reply = client.health()

        assert opener.url() == BASE_URL + "/health"
        assert opener.method() == "GET"
        assert opener.timeout() == 3.0
        assert opener.calls[-1][0].data is None
        assert reply == {"status": "ok", "providers": []}


class TestErrorMapping:
    def test_http_error_shows_detail_string(self):
        transport = make_transport(http_error(502, b'{"detail": "boom"}'))

        with pytest.raises(BackendError, match="boom") as raised:
            transport.post("/palette/demystify", {}, timeout=1.0)

        assert "Backend error 502" in str(raised.value)

    def test_http_error_joins_string_list_detail(self):
        transport = make_transport(
            http_error(422, b'{"detail": ["First problem", "Second problem"]}')
        )

        with pytest.raises(BackendError, match="First problem; Second problem"):
            transport.post("/palette/demystify", {}, timeout=1.0)

    def test_http_error_shows_validation_message_from_dict_list_detail(self):
        detail = [{"loc": ["body", "physical_palette_data"], "msg": "Input should be a valid list"}]
        transport = make_transport(http_error(422, json.dumps({"detail": detail}).encode("utf-8")))

        with pytest.raises(BackendError, match="Input should be a valid list"):
            transport.post("/palette/demystify", {}, timeout=1.0)

    def test_http_error_without_json_body_uses_reason(self):
        transport = make_transport(http_error(502, b"<html>down</html>"))

        with pytest.raises(BackendError, match="Backend error 502: Bad Gateway"):
            transport.post("/palette/demystify", {}, timeout=1.0)

    def test_url_error_says_cannot_reach_with_start_hint(self):
        transport = make_transport(urllib.error.URLError("Connection refused"))

        with pytest.raises(BackendError) as raised:
            transport.get("/health", timeout=1.0)

        message = str(raised.value)
        assert f"Cannot reach the StudioMuse backend at {BASE_URL}" in message
        assert "uvicorn api:app" in message

    def test_connection_error_says_cannot_reach(self):
        transport = make_transport(ConnectionError("WinError 10061"))

        with pytest.raises(BackendError, match="Cannot reach"):
            transport.post("/palette/create", {"entry_text": "x"}, timeout=1.0)

    def test_timeout_says_the_backend_did_not_answer(self):
        transport = make_transport(socket.timeout("timed out"))

        with pytest.raises(BackendError, match="did not answer within 180 seconds"):
            transport.post("/palette/create", {"entry_text": "x"}, timeout=180.0)

    def test_invalid_json_reply_is_an_invalid_reply(self):
        transport = make_transport(b"<html>not json</html>")

        with pytest.raises(BackendError, match="invalid reply"):
            transport.get("/health", timeout=1.0)
