"""HTTP tests for backend/api.py against create_app with a fake registry."""

import json
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from api import build_default_registry, create_app
from llm.llm_types import LLMError, LLMResult, MissingApiKeyError
from llm.provider_registry import ProviderDescriptor, ProviderRegistry

_DEMYSTIFY_BODY = {
    "gimp_palette_colors": {"Color 1": {"R": 0.5, "G": 0.2, "B": 0.1, "A": 1.0}},
    "physical_palette_data": ["Ultramarine"],
    "llm_provider": "gemini",
    "temperature": 0.7,
}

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
    }
)

_EXPECTED_HEALTH = {
    "status": "ok",
    "providers": [
        {"name": "gemini", "label": "Google Gemini"},
        {"name": "perplexity", "label": "Perplexity Sonar"},
    ],
}


class StubLLM:
    """Returns one canned reply or raises one canned error, per call."""

    def __init__(self, provider: str, reply: str = "", error: Exception | None = None) -> None:
        self.provider = provider
        self.reply = reply
        self.error = error
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> LLMResult:
        self.prompts.append(prompt)
        if self.error is not None:
            raise self.error
        return LLMResult(text=self.reply, provider=self.provider)


def _registry(reply: str = "", error: Exception | None = None) -> ProviderRegistry:
    def factory(provider: str) -> Callable[[float], StubLLM]:
        return lambda temperature: StubLLM(provider, reply=reply, error=error)

    return ProviderRegistry(
        {
            "gemini": (ProviderDescriptor("gemini", "Google Gemini"), factory("gemini")),
            "perplexity": (
                ProviderDescriptor("perplexity", "Perplexity Sonar"),
                factory("perplexity"),
            ),
        }
    )


def test_health_lists_both_provider_descriptors():
    client = TestClient(create_app(_registry()))

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == _EXPECTED_HEALTH


def test_demystify_returns_200_with_mappings():
    client = TestClient(create_app(_registry(reply=_DEMYSTIFY_REPLY)))

    response = client.post("/palette/demystify", json=_DEMYSTIFY_BODY)

    assert response.status_code == 200
    assert response.json() == {
        "provider": "gemini",
        "mappings": [
            {
                "gimp_color_name": "Color 1",
                "rgb_color": "rgb(0.5, 0.2, 0.1)",
                "physical_color_name": "Ultramarine",
                "mixing_suggestions": "straight from the tube",
            }
        ],
    }


def test_unknown_provider_is_400_detail_lists_valid_names():
    client = TestClient(create_app(_registry()))

    response = client.post(
        "/palette/demystify", json={**_DEMYSTIFY_BODY, "llm_provider": "nope"}
    )

    assert response.status_code == 400
    detail = response.json()["detail"]
    assert '"nope"' in detail
    assert "gemini" in detail
    assert "perplexity" in detail


@pytest.mark.parametrize("temperature", [5, -1])
def test_out_of_range_temperature_is_422(temperature: float):
    client = TestClient(create_app(_registry()))

    response = client.post(
        "/palette/demystify", json={**_DEMYSTIFY_BODY, "temperature": temperature}
    )

    assert response.status_code == 422


def test_llm_error_maps_to_502_detail_x():
    client = TestClient(create_app(_registry(error=LLMError("x"))))

    response = client.post("/palette/demystify", json=_DEMYSTIFY_BODY)

    assert response.status_code == 502
    assert response.json() == {"detail": "x"}


def test_prose_reply_maps_to_502():
    client = TestClient(create_app(_registry(reply="Here is a nice palette for you.")))

    response = client.post("/palette/demystify", json=_DEMYSTIFY_BODY)

    assert response.status_code == 502
    assert "not valid JSON" in response.json()["detail"]


def test_missing_api_key_maps_to_503_with_its_message():
    def factory(temperature: float) -> StubLLM:
        raise MissingApiKeyError("gemini API key is not set")

    registry = ProviderRegistry(
        {
            "gemini": (ProviderDescriptor("gemini", "Google Gemini"), factory),
            "perplexity": (ProviderDescriptor("perplexity", "Perplexity Sonar"), factory),
        }
    )
    client = TestClient(create_app(registry))

    response = client.post("/palette/demystify", json=_DEMYSTIFY_BODY)

    assert response.status_code == 503
    assert response.json() == {"detail": "gemini API key is not set"}


def test_create_returns_200_with_palette():
    client = TestClient(create_app(_registry(reply=_CREATE_REPLY)))

    response = client.post(
        "/palette/create",
        json={"entry_text": "Mont Marte 52", "llm_provider": "perplexity", "temperature": 0.7},
    )

    assert response.status_code == 200
    assert response.json() == {
        "provider": "perplexity",
        "palette": {
            "set_name": "Mont Marte 52 Piece Oil Pastel Kit",
            "colors": ["Cadmium Orange", "Crimson"],
            "piece_count": 52,
            "additional_notes": "",
        },
    }


def test_create_reply_without_colors_maps_to_502():
    client = TestClient(create_app(_registry(reply=json.dumps({"set_name": "Some Kit"}))))

    response = client.post("/palette/create", json={"entry_text": "Some Kit"})

    assert response.status_code == 502
    assert "colors" in response.json()["detail"]


def test_build_default_registry_descriptors_without_keys():
    registry = build_default_registry({})

    assert registry.descriptors() == (
        ProviderDescriptor("gemini", "Google Gemini"),
        ProviderDescriptor("perplexity", "Perplexity Sonar"),
    )


def test_resolving_gemini_without_key_raises_missing_api_key():
    registry = build_default_registry({})

    with pytest.raises(MissingApiKeyError):
        registry.resolve("gemini", 0.7)
