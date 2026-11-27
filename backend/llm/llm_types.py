"""Typed settings, results and errors shared by every LLM provider."""

from dataclasses import dataclass


@dataclass(frozen=True)
class LLMSettings:
    """Configuration injected into one LLM provider instance."""

    model: str
    temperature: float
    max_output_tokens: int
    timeout_seconds: float
    api_key: str


@dataclass(frozen=True)
class LLMResult:
    """A usable text reply from an LLM provider."""

    text: str
    provider: str


class LLMError(Exception):
    """Raised when an LLM request fails or returns unusable output."""


class MissingApiKeyError(LLMError):
    """Raised when a provider's API key is missing or blank."""
