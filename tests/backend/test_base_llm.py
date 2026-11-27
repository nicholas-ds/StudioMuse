"""Tests for BaseLLM validation, typed results and error wrapping."""

import pytest

from llm.base_llm import BaseLLM
from llm.llm_types import LLMError, LLMResult, LLMSettings, MissingApiKeyError


def _settings(api_key: str = "test-key") -> LLMSettings:
    return LLMSettings(
        model="fake-model",
        temperature=0.2,
        max_output_tokens=100,
        timeout_seconds=5.0,
        api_key=api_key,
    )


class FakeLLM(BaseLLM):
    """Test double whose _send outcome is chosen per test."""

    def __init__(self, settings: LLMSettings, outcome) -> None:
        self._outcome = outcome
        super().__init__(settings)

    @property
    def provider_name(self) -> str:
        return "fake"

    def _send(self, prompt: str) -> str | None:
        if isinstance(self._outcome, Exception):
            raise self._outcome
        return self._outcome


def test_empty_api_key_raises_missing_api_key_error():
    with pytest.raises(MissingApiKeyError) as excinfo:
        FakeLLM(_settings(api_key=""), outcome="hi")
    assert "fake API key is not set" in str(excinfo.value)


def test_whitespace_api_key_raises_missing_api_key_error():
    with pytest.raises(MissingApiKeyError):
        FakeLLM(_settings(api_key="   "), outcome="hi")


def test_complete_returns_llm_result_with_text_and_provider():
    llm = FakeLLM(_settings(), outcome="hi")

    assert llm.complete("prompt") == LLMResult(text="hi", provider="fake")


@pytest.mark.parametrize("outcome", [None, "   "])
def test_blank_reply_raises_llm_error_with_empty_reply_message(outcome):
    llm = FakeLLM(_settings(), outcome=outcome)

    with pytest.raises(LLMError) as excinfo:
        llm.complete("prompt")

    assert "empty reply" in str(excinfo.value)


def test_runtime_error_is_wrapped_as_llm_error_with_cause():
    llm = FakeLLM(_settings(), outcome=RuntimeError("boom"))

    with pytest.raises(LLMError) as excinfo:
        llm.complete("prompt")

    message = str(excinfo.value)
    assert "boom" in message
    assert "fake" in message
    assert isinstance(excinfo.value.__cause__, RuntimeError)


def test_llm_error_from_send_passes_through_unchanged():
    llm = FakeLLM(_settings(), outcome=LLMError("x"))

    with pytest.raises(LLMError) as excinfo:
        llm.complete("prompt")

    assert str(excinfo.value) == "x"
    assert excinfo.value.__cause__ is None


def test_error_messages_never_contain_the_api_key():
    llm = FakeLLM(_settings(api_key="secret-key"), outcome=RuntimeError("boom"))

    with pytest.raises(LLMError) as excinfo:
        llm.complete("prompt")

    assert "secret-key" not in str(excinfo.value)
