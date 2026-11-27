"""Tests for the measurement models."""
import pytest

from core.models.measurement_models import (
    Measurement,
    MeasurementCollection,
    MeasurementLoadError,
)


@pytest.mark.parametrize("bad_value", ["abc", None, "nan", "inf"])
def test_from_dict_returns_none_for_bad_values(bad_value) -> None:
    assert Measurement.from_dict({"name": "a", "value": bad_value}) is None


def test_collection_skips_rows_with_bad_values() -> None:
    data = {
        "name": "Proportia",
        "measurements": [
            {"name": "bad", "value": "abc"},
            {"name": "good", "value": 2.5, "unit": "px", "group": "Face"},
        ],
    }
    loaded = MeasurementCollection.from_dict(data)
    assert loaded.get_measurement_count() == 1
    assert loaded.measurements[0].name == "good"
    assert loaded.measurements[0].value == 2.5


def test_legacy_list_format_loads() -> None:
    loaded = MeasurementCollection.from_dict([{"name": "a", "value": 1}])
    assert loaded.name == "Imported Measurements"
    assert loaded.get_measurement_count() == 1
    assert loaded.measurements[0].group == "Default"
    assert loaded.measurements[0].unit == "cm"


def test_round_trip_with_two_groups() -> None:
    collection = MeasurementCollection(
        name="Proportia Measurements",
        measurements=[
            Measurement(name="head", value=1.0, unit="cm", group="Body"),
            Measurement(name="eye", value=2.0, unit="px", group="Face"),
        ],
    )
    loaded = MeasurementCollection.from_dict(collection.to_dict())
    assert loaded.measurements == collection.measurements
    assert loaded.name == collection.name
    assert loaded.created_date == collection.created_date
    assert loaded.get_groups() == ["Body", "Face"]


def test_from_json_keeps_valid_rows() -> None:
    loaded = MeasurementCollection.from_json(
        '{"measurements":[{"name":"a","value":"abc"},{"name":"b","value":3}]}'
    )
    assert loaded.get_measurement_count() == 1
    assert loaded.measurements[0].name == "b"


def test_from_json_raises_on_invalid_json() -> None:
    with pytest.raises(MeasurementLoadError):
        MeasurementCollection.from_json("{bad")
