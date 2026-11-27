"""Perplexity chat-completions provider on the shared BaseLLM seam."""

from collections.abc import Callable, Mapping
from typing import Any

import requests

from llm.base_llm import BaseLLM
from llm.llm_types import LLMError, LLMSettings

_CHAT_COMPLETIONS_URL = "https://api.perplexity.ai/chat/completions"


class PerplexityLLM(BaseLLM):
    """Sends prompts to Perplexity's OpenAI-style chat completions endpoint."""

    def __init__(self, settings: LLMSettings, post: Callable[..., Any] = requests.post) -> None:
        super().__init__(settings)
        self._post = post

    @property
    def provider_name(self) -> str:
        return "perplexity"

    def _send(self, prompt: str) -> str | None:
        response = self._post(
            _CHAT_COMPLETIONS_URL,
            headers={
                "Authorization": f"Bearer {self._settings.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self._settings.model,
                "temperature": self._settings.temperature,
                "max_tokens": self._settings.max_output_tokens,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=self._settings.timeout_seconds,
        )
        response.raise_for_status()
        try:
            content = response.json()["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMError("perplexity reply has an unexpected shape") from exc
        return content

    @classmethod
    def from_env(cls, temperature: float, environ: Mapping[str, str]) -> "PerplexityLLM":
        """Build the default provider from environment variables."""
        settings = LLMSettings(
            model="sonar-pro",
            temperature=temperature,
            max_output_tokens=2000,
            timeout_seconds=90.0,
            api_key=environ.get("PERPLEXITY_KEY", ""),
        )
        return cls(settings)
