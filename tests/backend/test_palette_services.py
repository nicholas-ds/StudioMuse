"""Tests for the palette services: prompt, LLM call, reply parsing, validation."""

import json

import pytest
from pydantic import ValidationError

from llm.json_reply_parser import JsonReplyParser, ReplyFormatError
from llm.llm_types import LLMError, LLMResult
from llm.prompts import add_physical_palette_prompt
from llm.provider_registry import ProviderRegistry, UnknownProviderError
from palette_services import (
    PaletteDemystifyService,
    PaletteReplyError,
    PhysicalPaletteService,
)
from schemas import PaletteDemystifyRequest, PhysicalPaletteRequest

_DEMYSTIFY_REPLY = """```json
[
  {"gimp_color_name": "Color 1", "rgb_color": "rgb(0.5, 0.2, 0.1)", "physical_color_name": "Burnt Sienna", "mixing_suggestions": "warm earth"},
  {"gimp_color_name": "Color 2", "rgb_color": "rgb(0.1, 0.1, 0.6)", "physical_color_name": "Ultramarine", "mixing_suggestions": "mix with white"}
]
```"""

_CREATE_REPLY = json.dumps({
    "set_name": "Mont Marte 52 Piece Oil Pastel Kit",
    "piece_count": "52",
    "colors": ["Cadmium Orange", "Crimson"],
    "additional_notes": "two near-duplicates",
})


class FakeLLM:
    """Returns one canned reply and records every prompt it was given."""

    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> LLMResult:
        self.prompts.append(prompt)
        return LLMResult(text=self.reply, provider="test-provider")


class FailingLLM:
    """Always fails, to check error propagation."""

    def complete(self, prompt: str) -> LLMResult:
        raise LLMError("gemini request failed: boom")


class FakeRegistry:
    """Returns one canned LLM for every resolve and records the lookups."""

    def __init__(self, llm: FakeLLM | FailingLLM) -> None:
        self._llm = llm
        self.resolved: list[tuple[str, float]] = []

    def resolve(self, name: str, temperature: float) -> FakeLLM | FailingLLM:
        self.resolved.append((name, temperature))
        return self._llm


def _demystify_request(**overrides) -> PaletteDemystifyRequest:
    values = {
        "gimp_palette_colors": {"Color 1": {"R": 0.5, "G": 0.2, "B": 0.1, "A": 1.0}},
        "physical_palette_data": ["Burnt Sienna", "Ultramarine"],
    }
    values.update(overrides)
    return PaletteDemystifyRequest(**values)


def _demystify_service(llm: FakeLLM | FailingLLM) -> tuple[PaletteDemystifyService, FakeRegistry]:
    registry = FakeRegistry(llm)
    return PaletteDemystifyService(registry, JsonReplyParser()), registry


def _create_service(llm: FakeLLM | FailingLLM) -> tuple[PhysicalPaletteService, FakeRegistry]:
    registry = FakeRegistry(llm)
    return PhysicalPaletteService(registry, JsonReplyParser()), registry


def test_demystify_parses_fenced_array_into_mappings():
    service, registry = _demystify_service(FakeLLM(_DEMYSTIFY_REPLY))

    response = service.run(_demystify_request())

    assert response.provider == "test-provider"
    expected = [
        {
            "gimp_color_name": "Color 1", "rgb_color": "rgb(0.5, 0.2, 0.1)",
            "physical_color_name": "Burnt Sienna", "mixing_suggestions": "warm earth",
        },
        {
            "gimp_color_name": "Color 2", "rgb_color": "rgb(0.1, 0.1, 0.6)",
            "physical_color_name": "Ultramarine", "mixing_suggestions": "mix with white",
        },
    ]
    assert [mapping.model_dump() for mapping in response.mappings] == expected
    assert registry.resolved == [("gemini", 0.7)]


def test_demystify_dict_reply_raises_palette_reply_error():
    service, _ = _demystify_service(FakeLLM('{"colors": []}'))

    with pytest.raises(PaletteReplyError) as excinfo:
        service.run(_demystify_request())

    assert "not a list of color mappings" in str(excinfo.value)


def test_demystify_prose_reply_raises_reply_format_error():
    service, _ = _demystify_service(FakeLLM("Here is a nice palette for you."))

    with pytest.raises(ReplyFormatError):
        service.run(_demystify_request())


def test_demystify_missing_and_non_string_fields_become_strings():
    reply = json.dumps(
        [{"gimp_color_name": "Color 1", "rgb_color": 0.5, "mixing_suggestions": None}]
    )
    service, _ = _demystify_service(FakeLLM(reply))

    response = service.run(_demystify_request())

    mapping = response.mappings[0]
    assert mapping.gimp_color_name == "Color 1"
    assert mapping.rgb_color == "0.5"
    assert mapping.physical_color_name == ""
    assert mapping.mixing_suggestions == "None"


def test_demystify_prompt_contains_color_names_and_palette_names():
    llm = FakeLLM(_DEMYSTIFY_REPLY)
    service, _ = _demystify_service(llm)

    service.run(_demystify_request())

    prompt = llm.prompts[0]
    assert '"Color 1"' in prompt
    assert '"R": 0.5' in prompt
    assert "Burnt Sienna" in prompt
    assert "Ultramarine" in prompt


def test_demystify_propagates_unknown_provider_error():
    service = PaletteDemystifyService(ProviderRegistry({}), JsonReplyParser())

    with pytest.raises(UnknownProviderError):
        service.run(_demystify_request(llm_provider="nope"))


def test_demystify_propagates_llm_error():
    service, _ = _demystify_service(FailingLLM())

    with pytest.raises(LLMError):
        service.run(_demystify_request())


def test_create_converts_digit_piece_count_to_int():
    service, registry = _create_service(FakeLLM(_CREATE_REPLY))

    response = service.run(
        PhysicalPaletteRequest(entry_text="Mont Marte 52 Piece Oil Pastel Kit")
    )

    assert response.provider == "test-provider"
    assert response.palette.set_name == "Mont Marte 52 Piece Oil Pastel Kit"
    assert response.palette.piece_count == 52
    assert response.palette.colors == ["Cadmium Orange", "Crimson"]
    assert response.palette.additional_notes == "two near-duplicates"
    assert registry.resolved == [("perplexity", 0.7)]


def test_create_missing_colors_raises_error_naming_colors():
    reply = json.dumps({"set_name": "Some Kit", "piece_count": None})
    service, _ = _create_service(FakeLLM(reply))

    with pytest.raises(PaletteReplyError) as excinfo:
        service.run(PhysicalPaletteRequest(entry_text="Some Kit"))

    assert "colors" in str(excinfo.value)


def test_create_list_reply_raises_palette_reply_error():
    service, _ = _create_service(FakeLLM("[1, 2]"))

    with pytest.raises(PaletteReplyError) as excinfo:
        service.run(PhysicalPaletteRequest(entry_text="Some Kit"))

    assert "not a palette object" in str(excinfo.value)


def test_create_prompt_contains_instruction_and_entry_text():
    llm = FakeLLM(_CREATE_REPLY)
    service, _ = _create_service(llm)

    service.run(PhysicalPaletteRequest(entry_text="Mont Marte 52 Piece Oil Pastel Kit"))

    assert add_physical_palette_prompt in llm.prompts[0]
    assert "The user's physical palette is: Mont Marte 52 Piece Oil Pastel Kit" in llm.prompts[0]


def test_create_propagates_unknown_provider_error():
    service = PhysicalPaletteService(ProviderRegistry({}), JsonReplyParser())

    with pytest.raises(UnknownProviderError):
        service.run(PhysicalPaletteRequest(entry_text="Some Kit", llm_provider="nope"))


@pytest.mark.parametrize(
    "overrides",
    [
        {"temperature": 5},
        {"physical_palette_data": []},
        {"physical_palette_data": ["   "]},
        {"gimp_palette_colors": {"Color 1": {"R": 1.5, "G": 0.2, "B": 0.1, "A": 1.0}}},
    ],
)
def test_demystify_rejects_invalid_requests(overrides):
    with pytest.raises(ValidationError):
        _demystify_request(**overrides)


def test_demystify_strips_palette_names():
    request = _demystify_request(physical_palette_data=["  Ultramarine  "])

    assert request.physical_palette_data == ["Ultramarine"]


def test_create_rejects_blank_entry_text():
    with pytest.raises(ValidationError):
        PhysicalPaletteRequest(entry_text="   ")


def test_create_strips_entry_text():
    request = PhysicalPaletteRequest(entry_text="  Mont Marte Kit  ")

    assert request.entry_text == "Mont Marte Kit"
