"""Gemini provider on the shared BaseLLM seam, using the google-genai SDK."""

from collections.abc import Callable, Mapping
from typing import Any

from llm.base_llm import BaseLLM
from llm.llm_types import LLMSettings


def _default_client_factory(settings: LLMSettings) -> Any:
    """Build the real google-genai client, importing the SDK lazily."""
    from google import genai
    from google.genai import types

    return genai.Client(
        api_key=settings.api_key,
        http_options=types.HttpOptions(timeout=int(settings.timeout_seconds * 1000)),
    )


class GeminiLLM(BaseLLM):
    """Sends prompts to Gemini through a google-genai client built once up front."""

    def __init__(
        self,
        settings: LLMSettings,
        client_factory: Callable[[LLMSettings], Any] | None = None,
    ) -> None:
        super().__init__(settings)
        if client_factory is None:
            client_factory = _default_client_factory
        self._client = client_factory(settings)

    @property
    def provider_name(self) -> str:
        return "gemini"

    def _send(self, prompt: str) -> str | None:
        from google.genai import types

        response = self._client.models.generate_content(
            model=self._settings.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=self._settings.temperature,
                max_output_tokens=self._settings.max_output_tokens,
            ),
        )
        return response.text

    @classmethod
    def from_env(cls, temperature: float, environ: Mapping[str, str]) -> "GeminiLLM":
        """Build the default provider from environment variables."""
        settings = LLMSettings(
            model="gemini-3.1-pro-preview",
            temperature=temperature,
            max_output_tokens=8192,
            timeout_seconds=120.0,
            api_key=environ.get("GEMINI_API_KEY", ""),
        )
        return cls(settings)
