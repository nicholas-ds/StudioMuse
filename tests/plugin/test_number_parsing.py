"""Tests for pure number parsing, sqrt(2) scaling, and the pure validators."""

import pytest

from core.measure.number_parser import NumberParseError, NumberParser
from core.measure.scaling import ScalingCalculator


def make_parser() -> NumberParser:
    return NumberParser()


def make_calculator() -> ScalingCalculator:
    return ScalingCalculator(NumberParser())


class TestNumberParser:
    def test_parses_decimal_point(self):
        assert make_parser().parse("12.5") == 12.5

    def test_parses_decimal_comma_with_surrounding_space(self):
        assert make_parser().parse(" 12,5 ") == 12.5

    def test_parses_zero(self):
        assert make_parser().parse("0") == 0.0

    def test_parses_scientific_notation(self):
        assert make_parser().parse("1e3") == 1000.0

    @pytest.mark.parametrize("text", ["", "abc", "5 cm", "nan", "inf", "-inf", "1,2,3"])
    def test_rejects_invalid_text(self, text):
        with pytest.raises(NumberParseError):
            make_parser().parse(text)

    def test_rejects_value_below_minimum(self):
        with pytest.raises(NumberParseError):
            make_parser().parse("-1", minimum=0)


class TestScalingCalculator:
    def test_scales_by_sqrt2_with_full_precision(self):
        result = make_calculator().scale_by_sqrt2("12.5", "cm")
        assert result.value == pytest.approx(17.67766952966369)
        assert result.unit == "cm"

    def test_display_text_rounds_to_two_decimals(self):
        result = make_calculator().scale_by_sqrt2("12.5", "cm")
        assert result.display_text() == "17.68 cm"

    def test_scales_zero(self):
        result = make_calculator().scale_by_sqrt2("0", "cm")
        assert result.value == 0.0
        assert result.display_text() == "0.00 cm"

    def test_rejects_nan_input(self):
        with pytest.raises(NumberParseError):
            make_calculator().scale_by_sqrt2("nan", "cm")
