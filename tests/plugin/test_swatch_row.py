"""Tests for the pure SwatchRow display data (run without gi)."""

from core.models.color_models import RgbColor
from core.palette.palette_types import MappingEntry
from tools.analysis.colorbitmagic.swatch_row import SwatchRow


def make_entry(color: RgbColor | None) -> MappingEntry:
    return MappingEntry(
        gimp_color_name="Color 1",
        color=color,
        physical_color_name="Ultramarine",
        mixing_suggestions="Mix with titanium white",
    )


def test_from_entry_maps_every_field() -> None:
    color = RgbColor(0.1, 0.2, 0.3)

    row = SwatchRow.from_entry(make_entry(color))

    assert row.title == "Color 1"
    assert row.subtitle == "Ultramarine"
    assert row.details == "Mix with titanium white"
    assert row.fill is color


def test_fill_rgb_returns_the_color_channels() -> None:
    row = SwatchRow.from_entry(make_entry(RgbColor(0.25, 0.5, 0.75)))

    assert row.fill_rgb() == (0.25, 0.5, 0.75)


def test_fill_rgb_returns_mid_grey_without_a_color() -> None:
    row = SwatchRow.from_entry(make_entry(None))

    assert row.fill_rgb() == (0.5, 0.5, 0.5)
