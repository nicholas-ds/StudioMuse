"""Typed request and response models for the backend HTTP contract."""

from typing import Any

from pydantic import BaseModel, Field, field_validator


class RgbaColor(BaseModel):
    """One GIMP palette color in normalized sRGB with alpha."""

    R: float = Field(ge=0, le=1)
    G: float = Field(ge=0, le=1)
    B: float = Field(ge=0, le=1)
    A: float = Field(ge=0, le=1)


def _strip_non_empty(value: Any) -> Any:
    """Strip strings before field constraints run, so blank input fails min_length."""
    return value.strip() if isinstance(value, str) else value


def _strip_items(value: list[str]) -> list[str]:
    stripped = [item.strip() for item in value]
    if any(not item for item in stripped):
        raise ValueError("list items must be non-empty after stripping")
    return stripped


class PaletteDemystifyRequest(BaseModel):
    """Request body of POST /palette/demystify."""

    gimp_palette_colors: dict[str, RgbaColor] = Field(min_length=1)
    physical_palette_data: list[str] = Field(min_length=1)
    llm_provider: str = "gemini"
    temperature: float = Field(default=0.7, ge=0, le=2)

    @field_validator("physical_palette_data")
    @classmethod
    def _reject_blank_names(cls, value: list[str]) -> list[str]:
        return _strip_items(value)


class PhysicalPaletteRequest(BaseModel):
    """Request body of POST /palette/create."""

    entry_text: str = Field(min_length=1)
    llm_provider: str = "perplexity"
    temperature: float = Field(default=0.7, ge=0, le=2)

    @field_validator("entry_text", mode="before")
    @classmethod
    def _strip_entry_text(cls, value: Any) -> Any:
        return _strip_non_empty(value)


class ColorMapping(BaseModel):
    """One GIMP color matched to a physical palette color."""

    gimp_color_name: str = ""
    rgb_color: str = ""
    physical_color_name: str = ""
    mixing_suggestions: str = ""


class PaletteDemystifyResponse(BaseModel):
    """Response body of POST /palette/demystify."""

    provider: str
    mappings: list[ColorMapping]


class PhysicalPaletteDraft(BaseModel):
    """One physical art-supply palette extracted from a model reply."""

    set_name: str
    colors: list[str] = Field(min_length=1)
    piece_count: int | None = None
    additional_notes: str = ""

    @field_validator("piece_count", mode="before")
    @classmethod
    def _digit_string_to_int(cls, value: Any) -> Any:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped.isdigit():
                raise ValueError("piece_count must be an integer, null or a digit string")
            return int(stripped)
        return value


class PhysicalPaletteResponse(BaseModel):
    """Response body of POST /palette/create."""

    provider: str
    palette: PhysicalPaletteDraft
