"""Tests for the pure RgbColor model."""
import pytest

from core.models.color_models import ColorParseError, RgbColor


@pytest.mark.parametrize(
    ("color", "expected"),
    [
        (RgbColor(0.5, 0.5, 0.5), "#808080"),
        (RgbColor(1.2, -0.1, 0.0), "#ff0000"),
        (RgbColor(0.0, 0.0, 0.0), "#000000"),
        (RgbColor(1.0, 1.0, 1.0), "#ffffff"),
    ],
)
def test_to_hex_rounds_and_clamps(color: RgbColor, expected: str) -> None:
    assert color.to_hex() == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("rgb(0.1, 0.2, 0.3)", (0.1, 0.2, 0.3)),
        ("rgba(0.1,0.2,0.3,1)", (0.1, 0.2, 0.3)),
        ("rgb(128, 0, 255)", (128 / 255, 0.0, 1.0)),
        ("#aabbcc", (170 / 255, 187 / 255, 204 / 255)),
        ("#abc", (170 / 255, 187 / 255, 204 / 255)),
    ],
)
def test_parse_accepts_supported_formats(text: str, expected: tuple) -> None:
    color = RgbColor.parse(text)
    assert (color.r, color.g, color.b) == pytest.approx(expected)


@pytest.mark.parametrize("text", ["N/A", "rgb(1,2)", "", "rgb(a, b, c)", "#abcd"])
def test_parse_rejects_unsupported_text(text: str) -> None:
    with pytest.raises(ColorParseError):
        RgbColor.parse(text)


def test_from_linear_mid_gray_is_near_808080() -> None:
    hex_value = RgbColor.from_linear(0.214, 0.214, 0.214).to_hex()
    for channel in (hex_value[1:3], hex_value[3:5], hex_value[5:7]):
        assert abs(int(channel, 16) - 128) <= 1


def test_readable_text_color_is_black_on_white() -> None:
    assert RgbColor(1.0, 1.0, 1.0).readable_text_color() == "#000000"


def test_readable_text_color_is_white_on_black() -> None:
    assert RgbColor(0.0, 0.0, 0.0).readable_text_color() == "#ffffff"
