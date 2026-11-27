"""Tests for the palette data models."""
from core.models.palette_models import ColorData, PaletteData, PhysicalPalette


def _physical_palette() -> PhysicalPalette:
    return PhysicalPalette(
        name="Ultramarine",
        colors=[
            ColorData(name="Color 1", hex_value="#102030", rgb={"r": 0.06, "g": 0.13, "b": 0.19})
        ],
        source="LLM",
        additional_notes="grainy",
        manufacturer="Winsor",
        description="desc",
        created_date="2026-01-01T00:00:00",
        version="1.0.0",
    )


def test_physical_palette_round_trip_by_fields() -> None:
    palette = _physical_palette()
    loaded = PhysicalPalette.from_dict(palette.to_dict())
    assert loaded.name == palette.name
    assert loaded.source == palette.source
    assert loaded.additional_notes == palette.additional_notes
    assert loaded.manufacturer == palette.manufacturer
    assert loaded.description == palette.description
    assert loaded.created_date == palette.created_date
    assert loaded.version == palette.version
    assert loaded.palette_type == palette.palette_type
    assert [color.to_dict() for color in loaded.colors] == [
        color.to_dict() for color in palette.colors
    ]


def test_old_format_without_source_loads_with_empty_source() -> None:
    data = {
        "name": "Old Palette",
        "colors": [{"name": "Color 1", "hex_value": "#000000"}],
        "palette_type": "physical",
    }
    loaded = PhysicalPalette.from_dict(data)
    assert loaded.source == ""
    assert loaded.get_color_count() == 1


def test_palette_data_round_trip() -> None:
    palette = PaletteData(
        name="GIMP palette",
        colors=[ColorData(name="Color 1", hex_value="#ffffff")],
        description="d",
        created_date="2026-01-01T00:00:00",
        version="1.0.0",
    )
    loaded = PaletteData.from_dict(palette.to_dict())
    assert loaded.name == palette.name
    assert loaded.created_date == palette.created_date
    assert [color.to_dict() for color in loaded.colors] == [
        color.to_dict() for color in palette.colors
    ]


def test_from_rgba_uses_rgbcolor_hex() -> None:
    assert ColorData.from_rgba("x", 0.5, 0.5, 0.5).hex_value == "#808080"
    assert ColorData.from_rgba("y", 1.2, -0.1, 0.0).hex_value == "#ff0000"
    assert ColorData.from_rgba("z", 0.5, 0.5, 0.5).rgb == {"r": 0.5, "g": 0.5, "b": 0.5}
