"""Abstract base class giving every LLM provider one typed result and errors."""

import logging
from abc import ABC, abstractmethod

from llm.llm_types import LLMError, LLMResult, LLMSettings, MissingApiKeyError

logger = logging.getLogger(__name__)


class BaseLLM(ABC):
    """Common validation and error wrapping around a provider-specific _send."""

    def __init__(self, settings: LLMSettings) -> None:
        if not settings.api_key or not settings.api_key.strip():
            raise MissingApiKeyError(f"{self.provider_name} API key is not set")
        self._settings = settings

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Registry name of the provider, e.g. "gemini"."""

    @abstractmethod
    def _send(self, prompt: str) -> str | None:
        """Send the prompt to the provider and return its text, or None."""

    def complete(self, prompt: str) -> LLMResult:
        """Return the provider's reply, raising LLMError on any failure."""
        provider = self.provider_name
        try:
            text = self._send(prompt)
        except LLMError:
            raise
        except Exception as exc:
            logger.error("%s request failed: %s", provider, exc)
            raise LLMError(f"{provider} request failed: {exc}") from exc
        if text is None or not text.strip():
            raise LLMError(f"{provider} returned an empty reply (blocked or truncated)")
        return LLMResult(text=text, provider=provider)
