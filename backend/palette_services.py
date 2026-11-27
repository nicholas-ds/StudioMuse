"""Endpoint logic for the palette endpoints, isolated from the HTTP layer."""

import json
from typing import Any

from pydantic import ValidationError

from llm.json_reply_parser import JsonReplyParser
from llm.llm_types import LLMResult
from llm.prompts import add_physical_palette_prompt, palette_dm_prompt
from llm.provider_registry import ProviderRegistry
from schemas import (
    ColorMapping,
    PaletteDemystifyRequest,
    PaletteDemystifyResponse,
    PhysicalPaletteDraft,
    PhysicalPaletteRequest,
    PhysicalPaletteResponse,
)

_MAPPING_FIELDS = (
    "gimp_color_name",
    "rgb_color",
    "physical_color_name",
    "mixing_suggestions",
)


class PaletteReplyError(ValueError):
    """The model reply parsed as JSON but has the wrong shape."""


def _string_field(item: dict[str, Any], field: str) -> str:
    value = item.get(field, "")
    return value if isinstance(value, str) else str(value)


def _is_list_of_dicts(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, dict) for item in value)


class PaletteDemystifyService:
    """Matches GIMP palette colors to a physical palette via an LLM."""

    def __init__(self, registry: ProviderRegistry, parser: JsonReplyParser) -> None:
        self._registry = registry
        self._parser = parser

    def run(self, request: PaletteDemystifyRequest) -> PaletteDemystifyResponse:
        llm = self._registry.resolve(request.llm_provider, request.temperature)
        colors_json = json.dumps(
            {
                name: color.model_dump()
                for name, color in request.gimp_palette_colors.items()
            },
            indent=2,
        )
        prompt = palette_dm_prompt.format(
            rgb_colors=colors_json,
            entry_text=json.dumps(request.physical_palette_data),
        )
        result: LLMResult = llm.complete(prompt)
        reply = self._parser.parse(result.text)
        if not _is_list_of_dicts(reply):
            raise PaletteReplyError("Model reply is not a list of color mappings")
        mappings = [
            ColorMapping(**{field: _string_field(item, field) for field in _MAPPING_FIELDS})
            for item in reply
        ]
        return PaletteDemystifyResponse(provider=result.provider, mappings=mappings)


class PhysicalPaletteService:
    """Drafts a physical palette from an art-supply set name via an LLM."""

    def __init__(self, registry: ProviderRegistry, parser: JsonReplyParser) -> None:
        self._registry = registry
        self._parser = parser

    def run(self, request: PhysicalPaletteRequest) -> PhysicalPaletteResponse:
        llm = self._registry.resolve(request.llm_provider, request.temperature)
        prompt = (
            f"{add_physical_palette_prompt}\n\n"
            f"The user's physical palette is: {request.entry_text}"
        )
        result: LLMResult = llm.complete(prompt)
        reply = self._parser.parse(result.text)
        return PhysicalPaletteResponse(
            provider=result.provider, palette=self._build_draft(reply)
        )

    @staticmethod
    def _build_draft(reply: Any) -> PhysicalPaletteDraft:
        if not isinstance(reply, dict):
            raise PaletteReplyError(
                "Model reply is not a palette object with set_name, colors, "
                "piece_count and additional_notes"
            )
        try:
            return PhysicalPaletteDraft.model_validate(reply)
        except ValidationError as error:
            issues = "; ".join(
                f"{'/'.join(str(part) for part in issue['loc'])}: {issue['msg']}"
                for issue in error.errors()
            )
            raise PaletteReplyError(
                f"Model reply does not match the palette format: {issues}"
            ) from error
