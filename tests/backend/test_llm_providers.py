"""Tests for the Perplexity and Gemini providers on the BaseLLM seam."""

from typing import Any

import pytest
import requests

import llm.gemini_llm as gemini_module
from llm.gemini_llm import GeminiLLM
from llm.llm_types import LLMError, LLMResult, LLMSettings, MissingApiKeyError
from llm.perplexity_llm import PerplexityLLM


class FakeResponse:
    """Minimal stand-in for a requests.Response."""

    def __init__(
        self,
        body: Any = None,
        json_error: Exception | None = None,
        status_error: Exception | None = None,
    ) -> None:
        self._body = body
        self._json_error = json_error
        self._status_error = status_error

    def raise_for_status(self) -> None:
        if self._status_error is not None:
            raise self._status_error

    def json(self) -> Any:
        if self._json_error is not None:
            raise self._json_error
        return self._body


class FakeGeminiResponse:
    def __init__(self, text: str | None) -> None:
        self.text = text


class FakeGeminiModels:
    def __init__(self, response: FakeGeminiResponse) -> None:
        self._response = response
        self.calls: list[dict] = []

    def generate_content(self, **kwargs: Any) -> FakeGeminiResponse:
        self.calls.append(kwargs)
        return self._response


class FakeGeminiClient:
    def __init__(self, response: FakeGeminiResponse) -> None:
        self.models = FakeGeminiModels(response)


def _perplexity_settings(**overrides: Any) -> LLMSettings:
    values: dict = dict(
        model="sonar-pro",
        temperature=0.2,
        max_output_tokens=2000,
        timeout_seconds=90.0,
        api_key="k",
    )
    values.update(overrides)
    return LLMSettings(**values)


def _gemini_settings(**overrides: Any) -> LLMSettings:
    values: dict = dict(
        model="gemini-fake-model",
        temperature=0.7,
        max_output_tokens=8192,
        timeout_seconds=120.0,
        api_key="g",
    )
    values.update(overrides)
    return LLMSettings(**values)


def test_perplexity_from_env_without_key_raises_and_never_posts(monkeypatch):
    calls: list = []

    def post(*args, **kwargs):
        calls.append((args, kwargs))
        return FakeResponse(body={"choices": [{"message": {"content": "hi"}}]})

    # The requests.post default is bound at class-definition time, so patch the
    # default itself to prove from_env fails before any request is attempted.
    monkeypatch.setattr(PerplexityLLM.__init__, "__defaults__", (post,))

    with pytest.raises(MissingApiKeyError):
        PerplexityLLM.from_env(temperature=0.2, environ={})

    assert calls == []


def test_perplexity_complete_posts_expected_request_and_returns_result():
    calls: list = []

    def post(url, **kwargs):
        calls.append((url, kwargs))
        return FakeResponse(body={"choices": [{"message": {"content": "hi"}}]})

    llm = PerplexityLLM(_perplexity_settings(), post=post)

    assert llm.complete("p") == LLMResult(text="hi", provider="perplexity")

    url, kwargs = calls[0]
    assert url == "https://api.perplexity.ai/chat/completions"
    assert kwargs["timeout"] == 90
    assert kwargs["headers"]["Authorization"] == "Bearer k"
    assert kwargs["headers"]["Content-Type"] == "application/json"
    assert kwargs["json"] == {
        "model": "sonar-pro",
        "temperature": 0.2,
        "max_tokens": 2000,
        "messages": [{"role": "user", "content": "p"}],
    }


@pytest.mark.parametrize(
    ("response", "message_part"),
    [
        (FakeResponse(body={"choices": []}), "unexpected shape"),
        (FakeResponse(body={}), "unexpected shape"),
        (FakeResponse(json_error=ValueError("bad json")), "unexpected shape"),
        (FakeResponse(status_error=requests.HTTPError("500")), "perplexity request failed"),
    ],
    ids=["empty-choices", "empty-body", "bad-json", "http-error"],
)
def test_perplexity_bad_replies_raise_llm_error(response, message_part):
    llm = PerplexityLLM(_perplexity_settings(), post=lambda *args, **kwargs: response)

    with pytest.raises(LLMError) as excinfo:
        llm.complete("p")

    assert message_part in str(excinfo.value)


def test_perplexity_from_env_builds_sonar_pro_settings():
    captured: list = []

    class RecordingPerplexityLLM(PerplexityLLM):
        def __init__(self, settings, post=requests.post):
            captured.append(settings)
            super().__init__(settings, post)

    RecordingPerplexityLLM.from_env(temperature=0.5, environ={"PERPLEXITY_KEY": "env-key"})

    assert captured == [
        LLMSettings(
            model="sonar-pro",
            temperature=0.5,
            max_output_tokens=2000,
            timeout_seconds=90.0,
            api_key="env-key",
        )
    ]


def test_gemini_none_text_raises_llm_error_with_empty_reply_message():
    client = FakeGeminiClient(FakeGeminiResponse(None))
    llm = GeminiLLM(_gemini_settings(), client_factory=lambda settings: client)

    with pytest.raises(LLMError) as excinfo:
        llm.complete("p")

    assert "empty reply" in str(excinfo.value)


def test_gemini_complete_returns_result_and_requests_configured_model():
    client = FakeGeminiClient(FakeGeminiResponse("x"))
    llm = GeminiLLM(_gemini_settings(), client_factory=lambda settings: client)

    assert llm.complete("p") == LLMResult(text="x", provider="gemini")

    assert len(client.models.calls) == 1
    kwargs = client.models.calls[0]
    assert kwargs["model"] == "gemini-fake-model"
    assert kwargs["contents"] == "p"


def test_gemini_from_env_without_key_raises_and_never_builds_client(monkeypatch):
    calls: list = []

    def factory(settings):
        calls.append(settings)
        return object()

    monkeypatch.setattr(gemini_module, "_default_client_factory", factory)

    with pytest.raises(MissingApiKeyError):
        GeminiLLM.from_env(temperature=0.7, environ={})

    assert calls == []
