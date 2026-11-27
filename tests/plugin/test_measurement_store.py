"""Tests for MeasurementStore file storage and MeasurementEdits."""

from pathlib import Path

import pytest

from core.measure.measurement_store import (
    SAVED_DIMENSIONS_SUB_PATH,
    MeasurementEdits,
    MeasurementStore,
)
from core.models.measurement_models import Measurement, MeasurementCollection
from core.storage.json_file_store import JsonFileStore, JsonSaveError
from core.storage.user_data_directory import UserDataDirectory

FILE_NAME = "saved_dimensions.json"


def make_store(tmp_path: Path) -> MeasurementStore:
    return MeasurementStore(tmp_path / FILE_NAME, JsonFileStore())


def make_collection(*measurements: Measurement) -> MeasurementCollection:
    return MeasurementCollection(name="Test Collection", measurements=list(measurements))


class TestSaveAndLoad:
    def test_round_trip_keeps_two_groups(self, tmp_path):
        store = make_store(tmp_path)
        collection = make_collection(
            Measurement(name="head", value=17.68, unit="cm", group="Face"),
            Measurement(name="arm", value=60.0, unit="cm", group="Body"),
        )

        store.save(collection)
        loaded = store.load()

        assert loaded.measurements == collection.measurements
        assert loaded.get_groups() == ["Body", "Face"]

    def test_round_trip_keeps_metadata(self, tmp_path):
        store = make_store(tmp_path)
        collection = make_collection(Measurement(name="a", value=1.0))
        collection.description = "desc"

        store.save(collection)
        loaded = store.load()

        assert loaded.name == "Test Collection"
        assert loaded.description == "desc"
        assert loaded.created_date == collection.created_date

    def test_save_failure_raises_json_save_error(self, tmp_path):
        # allow_nan=False: a non-finite value cannot be serialized.
        blocked = make_collection(Measurement(name="bad", value=float("nan")))

        with pytest.raises(JsonSaveError):
            make_store(tmp_path).save(blocked)
        assert not (tmp_path / FILE_NAME).exists()

    def test_missing_file_gives_empty_collection(self, tmp_path):
        loaded = make_store(tmp_path).load()

        assert loaded.measurements == []

    def test_corrupt_file_gives_empty_collection_and_moves_file_aside(self, tmp_path):
        path = tmp_path / FILE_NAME
        path.write_text("[{", encoding="utf-8")

        loaded = make_store(tmp_path).load()

        assert loaded.measurements == []
        assert not path.exists()
        corrupt_files = list(tmp_path.glob(f"{FILE_NAME}.corrupt-*"))
        assert len(corrupt_files) == 1
        assert corrupt_files[0].read_text(encoding="utf-8") == "[{"

    def test_legacy_list_format_still_loads(self, tmp_path):
        path = tmp_path / FILE_NAME
        path.write_text('[{"name": "a", "value": 1}]', encoding="utf-8")

        loaded = make_store(tmp_path).load()

        assert len(loaded.measurements) == 1
        assert loaded.measurements[0].name == "a"
        assert loaded.measurements[0].value == 1.0
        assert loaded.measurements[0].group == "Default"

    def test_one_bad_row_does_not_crash_the_load(self, tmp_path):
        path = tmp_path / FILE_NAME
        path.write_text(
            '[{"name": "bad", "value": "abc"}, {"name": "good", "value": 2.5}]',
            encoding="utf-8",
        )

        loaded = make_store(tmp_path).load()

        assert [m.name for m in loaded.measurements] == ["good"]


class TestForGimpPath:
    def test_store_lives_at_the_user_data_path(self, monkeypatch, tmp_path):
        root = tmp_path / "gimp" / "studiomuse"
        legacy = tmp_path / "gimp" / "plug-ins"
        fake_for_gimp = classmethod(lambda cls: UserDataDirectory(root, legacy))
        monkeypatch.setattr(UserDataDirectory, "for_gimp", fake_for_gimp)

        store = MeasurementStore.for_gimp()

        assert store.path == root / SAVED_DIMENSIONS_SUB_PATH
        assert SAVED_DIMENSIONS_SUB_PATH == "data/tools/structure/saved_dimensions.json"


class TestRemove:
    def test_duplicate_rows_remove_only_the_targeted_object(self):
        first = Measurement(name="arm", value=60.0)
        second = Measurement(name="arm", value=60.0)
        collection = make_collection(first, second)

        updated = MeasurementEdits.remove(collection, second)

        assert len(updated.measurements) == 1
        assert updated.measurements[0] is first
        assert updated is not collection

    def test_input_collection_is_unchanged(self):
        first = Measurement(name="arm", value=60.0)
        second = Measurement(name="leg", value=90.0)
        collection = make_collection(first, second)

        MeasurementEdits.remove(collection, second)

        assert len(collection.measurements) == 2
        assert collection.measurements[0] is first
        assert collection.measurements[1] is second

    def test_keeps_collection_metadata(self):
        collection = make_collection(Measurement(name="a", value=1.0))
        collection.description = "desc"

        updated = MeasurementEdits.remove(collection, collection.measurements[0])

        assert updated.name == "Test Collection"
        assert updated.description == "desc"
        assert updated.created_date == collection.created_date


class TestRename:
    def test_rename_changes_only_the_target(self):
        first = Measurement(name="arm", value=60.0)
        second = Measurement(name="arm", value=60.0)
        collection = make_collection(first, second)

        updated = MeasurementEdits.rename(collection, first, "forearm")

        assert updated.measurements[0].name == "forearm"
        assert updated.measurements[0] is not first
        assert updated.measurements[1] is second
        assert updated.measurements[1].name == "arm"

    def test_input_collection_is_unchanged(self):
        first = Measurement(name="arm", value=60.0)
        collection = make_collection(first)

        MeasurementEdits.rename(collection, first, "forearm")

        assert collection.measurements[0] is first
        assert collection.measurements[0].name == "arm"

    def test_rename_keeps_other_fields(self):
        measurement = Measurement(name="arm", value=60.0, unit="px", group="Body")
        collection = make_collection(measurement)

        updated = MeasurementEdits.rename(collection, measurement, "forearm")

        renamed = updated.measurements[0]
        assert renamed.value == 60.0
        assert renamed.unit == "px"
        assert renamed.group == "Body"
