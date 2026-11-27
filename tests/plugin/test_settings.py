"""Tests for the unit catalog, canvas settings, settings store and service."""

import math
from pathlib import Path

import pytest

from core.measure.units import Unit
from core.settings.settings_models import CanvasSettings
from core.settings.settings_store import SettingsService, SettingsStore
from core.storage.json_file_store import JsonFileStore


def make_store(tmp_path: Path) -> SettingsStore:
    return SettingsStore(tmp_path / "settings.json", JsonFileStore())


class TestUnitParse:
    @pytest.mark.parametrize(
        "text, expected",
        [
            ("cm", Unit.CM),
            ("in", Unit.INCH),
            ("px", Unit.PIXEL),
            ("inches", Unit.INCH),
            ("inch", Unit.INCH),
            ("pixels", Unit.PIXEL),
        ],
    )
    def test_accepts_values_labels_and_legacy_names(self, text, expected):
        assert Unit.parse(text) is expected

    def test_unknown_text_raises_value_error(self):
        with pytest.raises(ValueError):
            Unit.parse("furlong")


class TestUnitCatalog:
    def test_labels(self):
        assert Unit.CM.label == "cm"
        assert Unit.INCH.label == "inches"
        assert Unit.PIXEL.label == "pixels"

    def test_values_are_the_storage_ids(self):
        assert [unit.value for unit in Unit] == ["cm", "in", "px"]


class TestCanvasSettings:
    def test_default_is_800x600_cm(self):
        assert CanvasSettings.default() == CanvasSettings(
            width=800.0, height=600.0, unit=Unit.CM
        )

    def test_from_dict_accepts_legacy_unit_name(self):
        settings = CanvasSettings.from_dict(
            {"width": 10, "height": 20, "unit": "inches"}
        )
        assert settings == CanvasSettings(width=10.0, height=20.0, unit=Unit.INCH)

    def test_from_dict_with_bad_width_gives_default(self):
        assert CanvasSettings.from_dict({"width": "x"}) == CanvasSettings.default()

    def test_from_dict_of_junk_gives_default(self):
        assert CanvasSettings.from_dict("junk") == CanvasSettings.default()
        assert CanvasSettings.from_dict(None) == CanvasSettings.default()

    def test_to_dict_round_trip(self):
        settings = CanvasSettings(width=12.5, height=7.0, unit=Unit.PIXEL)
        assert CanvasSettings.from_dict(settings.to_dict()) == settings

    @pytest.mark.parametrize(
        "width, height",
        [(0, 600), (-1, 600), (600, 0), (math.nan, 600), (math.inf, 600)],
    )
    def test_is_valid_rejects_non_positive_and_non_finite(self, width, height):
        assert not CanvasSettings(width=width, height=height, unit=Unit.CM).is_valid()

    def test_is_valid_rejects_non_unit_value(self):
        assert not CanvasSettings(width=800, height=600, unit="cm").is_valid()

    def test_is_valid_accepts_positive_finite_settings(self):
        assert CanvasSettings(width=800, height=600, unit=Unit.CM).is_valid()


class TestSettingsStore:
    def test_missing_file_loads_default(self, tmp_path):
        assert make_store(tmp_path).load() == CanvasSettings.default()

    def test_save_load_round_trip(self, tmp_path):
        store = make_store(tmp_path)
        settings = CanvasSettings(width=1024, height=768, unit=Unit.INCH)

        store.save(settings)

        assert make_store(tmp_path).load() == settings

    def test_saved_file_is_valid_json_with_unit_value(self, tmp_path):
        store = make_store(tmp_path)

        store.save(CanvasSettings(width=300, height=200, unit=Unit.PIXEL))

        assert (tmp_path / "settings.json").read_text(encoding="utf-8") == (
            '{\n  "width": 300,\n  "height": 200,\n  "unit": "px"\n}'
        )

    def test_corrupt_file_loads_default_and_is_moved_aside(self, tmp_path):
        path = tmp_path / "settings.json"
        path.write_text("[{", encoding="utf-8")

        assert make_store(tmp_path).load() == CanvasSettings.default()
        corrupt_files = list(tmp_path.glob("settings.json.corrupt-*"))
        assert len(corrupt_files) == 1
        assert corrupt_files[0].read_text(encoding="utf-8") == "[{"


class TestSettingsService:
    def test_invalid_update_returns_false_and_writes_nothing(self, tmp_path):
        store = make_store(tmp_path)
        service = SettingsService(store)
        invalid = CanvasSettings(width=0, height=600, unit=Unit.CM)

        assert service.update(invalid) is False
        assert not (tmp_path / "settings.json").exists()
        assert service.current() == CanvasSettings.default()

    def test_valid_update_notifies_subscriber_once_and_persists(self, tmp_path):
        service = SettingsService(make_store(tmp_path))
        seen = []
        service.subscribe(seen.append)
        settings = CanvasSettings(width=300, height=200, unit=Unit.PIXEL)

        assert service.update(settings) is True
        assert seen == [settings]
        assert service.current() == settings
        assert make_store(tmp_path).load() == settings

    def test_current_is_loaded_from_the_store(self, tmp_path):
        make_store(tmp_path).save(CanvasSettings(width=640, height=480, unit=Unit.INCH))

        service = SettingsService(make_store(tmp_path))

        assert service.current() == CanvasSettings(width=640, height=480, unit=Unit.INCH)

    def test_failing_subscriber_does_not_break_the_update(self, tmp_path):
        service = SettingsService(make_store(tmp_path))

        def broken(settings):
            raise RuntimeError("subscriber exploded")

        service.subscribe(broken)
        settings = CanvasSettings(width=300, height=200, unit=Unit.PIXEL)

        assert service.update(settings) is True
        assert make_store(tmp_path).load() == settings
