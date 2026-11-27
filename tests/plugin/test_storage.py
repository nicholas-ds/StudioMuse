"""Tests for user data storage paths and atomic JSON file handling."""

from datetime import datetime
from pathlib import Path

import pytest

from core.storage.json_file_store import JsonFileStore, JsonSaveError
from core.storage.user_data_directory import UserDataDirectory
from core.utils import file_io


def make_store() -> JsonFileStore:
    return JsonFileStore()


def make_directory(tmp_path: Path) -> UserDataDirectory:
    return UserDataDirectory(tmp_path / "data", tmp_path / "plug-ins")


class TestPathFor:
    def test_plugin_name_none_maps_to_root(self, tmp_path):
        directory = make_directory(tmp_path)
        assert directory.path_for("settings.json") == tmp_path / "data" / "settings.json"

    def test_plugin_name_studiomuse_maps_to_root(self, tmp_path):
        directory = make_directory(tmp_path)
        assert (
            directory.path_for("settings.json", "studiomuse")
            == tmp_path / "data" / "settings.json"
        )

    def test_other_plugin_gets_own_folder(self, tmp_path):
        directory = make_directory(tmp_path)
        assert (
            directory.path_for("physical_palettes/a.json", "colorBitMagic")
            == tmp_path / "data" / "colorBitMagic" / "physical_palettes" / "a.json"
        )


class TestLegacyMigration:
    def test_legacy_file_is_copied_on_first_use_and_kept(self, tmp_path):
        legacy_file = tmp_path / "plug-ins" / "studiomuse" / "settings.json"
        legacy_file.parent.mkdir(parents=True)
        legacy_file.write_text('{"unit": "cm"}', encoding="utf-8")

        directory = make_directory(tmp_path)
        target = directory.path_for("settings.json", "studiomuse")

        assert target == tmp_path / "data" / "settings.json"
        assert target.read_text(encoding="utf-8") == '{"unit": "cm"}'
        assert legacy_file.read_text(encoding="utf-8") == '{"unit": "cm"}'

    def test_legacy_directory_is_copied_and_kept(self, tmp_path):
        legacy_dir = tmp_path / "plug-ins" / "colorBitMagic" / "physical_palettes"
        legacy_dir.mkdir(parents=True)
        (legacy_dir / "a.json").write_text('{"colors": ["red"]}', encoding="utf-8")
        (legacy_dir / "b.json").write_text('{"colors": ["blue"]}', encoding="utf-8")

        directory = make_directory(tmp_path)
        target = directory.path_for("physical_palettes", "colorBitMagic")

        assert (target / "a.json").read_text(encoding="utf-8") == '{"colors": ["red"]}'
        assert (target / "b.json").read_text(encoding="utf-8") == '{"colors": ["blue"]}'
        assert (legacy_dir / "a.json").exists()

    def test_existing_new_path_is_not_overwritten(self, tmp_path):
        legacy_file = tmp_path / "plug-ins" / "studiomuse" / "settings.json"
        legacy_file.parent.mkdir(parents=True)
        legacy_file.write_text("legacy", encoding="utf-8")
        new_file = tmp_path / "data" / "settings.json"
        new_file.parent.mkdir(parents=True)
        new_file.write_text("current", encoding="utf-8")

        directory = make_directory(tmp_path)
        target = directory.path_for("settings.json", "studiomuse")

        assert target == new_file
        assert target.read_text(encoding="utf-8") == "current"
        assert legacy_file.read_text(encoding="utf-8") == "legacy"

    def test_empty_sub_path_never_copies_the_legacy_code_folder(self, tmp_path):
        legacy_code = tmp_path / "plug-ins" / "studiomuse"
        (legacy_code / "core").mkdir(parents=True)

        directory = make_directory(tmp_path)
        assert directory.path_for("", None) == tmp_path / "data"
        assert not (tmp_path / "data" / "core").exists()


class TestJsonFileStoreSave:
    def test_save_then_load_round_trip_with_non_ascii(self, tmp_path):
        path = tmp_path / "nested" / "dir" / "data.json"
        data = {"name": "Grün ☤", "values": [1, 2.5, None]}

        make_store().save(path, data, indent=2)

        assert make_store().load(path, default=None) == data
        text = path.read_text(encoding="utf-8")
        assert "Grün ☤" in text

    def test_unserializable_value_raises_and_keeps_old_content(self, tmp_path):
        path = tmp_path / "data.json"
        make_store().save(path, {"old": True})

        with pytest.raises(JsonSaveError):
            make_store().save(path, {"x": {1, 2}})

        assert path.read_text(encoding="utf-8") == '{"old": true}'
        assert list(tmp_path.glob("*.tmp")) == []

    def test_nan_value_raises_json_save_error(self, tmp_path):
        with pytest.raises(JsonSaveError):
            make_store().save(tmp_path / "data.json", {"x": float("nan")})

    def test_save_error_wraps_original_cause(self, tmp_path):
        store = make_store()
        with pytest.raises(JsonSaveError) as raised:
            store.save(tmp_path / "data.json", {"x": {1, 2}})
        assert isinstance(raised.value.cause, TypeError)

    def test_save_error_is_an_oserror(self, tmp_path):
        with pytest.raises(OSError):
            make_store().save(tmp_path / "data.json", {"x": {1, 2}})


class TestJsonFileStoreLoad:
    def test_missing_file_returns_default(self, tmp_path):
        assert make_store().load(tmp_path / "missing.json", default=[]) == []

    def test_invalid_json_returns_default_and_moves_file_aside(self, tmp_path):
        path = tmp_path / "data.json"
        path.write_text("[{", encoding="utf-8")
        store = JsonFileStore(now=lambda: datetime(2026, 1, 2, 3, 4, 5))

        assert store.load(path, default=[]) == []
        corrupt = tmp_path / "data.json.corrupt-20260102-030405"
        assert corrupt.read_bytes() == b"[{"
        assert not path.exists()

    def test_undecodable_bytes_return_default_and_move_file_aside(self, tmp_path):
        path = tmp_path / "data.json"
        path.write_bytes(b"\xff\xfe{")

        assert make_store().load(path, default={"safe": True}) == {"safe": True}
        corrupt_files = list(tmp_path.glob("*.corrupt-*"))
        assert len(corrupt_files) == 1
        assert corrupt_files[0].read_bytes() == b"\xff\xfe{"

    def test_second_corrupt_file_same_second_gets_unique_name(self, tmp_path):
        store = JsonFileStore(now=lambda: datetime(2026, 1, 2, 3, 4, 5))
        first = tmp_path / "a.json"
        second = tmp_path / "b.json"

        for path in (first, second):
            path.write_text("[{", encoding="utf-8")
            assert store.load(path, default=None) is None

        corrupt_files = sorted(tmp_path.glob("*.corrupt-*"))
        assert len(corrupt_files) == 2
        assert corrupt_files[0].name != corrupt_files[1].name


class TestFileIoCompat:
    @pytest.fixture
    def gimp_paths(self, monkeypatch, tmp_path):
        root = tmp_path / "gimp" / "studiomuse"
        legacy_root = tmp_path / "gimp" / "plug-ins"
        fake_for_gimp = classmethod(
            lambda cls: UserDataDirectory(root, legacy_root)
        )
        monkeypatch.setattr(UserDataDirectory, "for_gimp", fake_for_gimp)
        return root, legacy_root

    def test_get_plugin_storage_path_uses_user_data_root(self, gimp_paths):
        root, _ = gimp_paths
        path = file_io.get_plugin_storage_path("settings.json", "studiomuse")
        assert path == str(root / "settings.json")

    def test_get_plugin_storage_path_outside_plugins_folder(self, gimp_paths):
        _, legacy_root = gimp_paths
        path = file_io.get_plugin_storage_path("data/x.json", None)
        assert not path.startswith(str(legacy_root))

    def test_save_and_load_json_data_round_trip(self, tmp_path):
        path = str(tmp_path / "data.json")

        assert file_io.save_json_data({"name": "Grün"}, path, indent=2) is True
        assert file_io.load_json_data(path, default=None) == {"name": "Grün"}

    def test_load_json_data_missing_file_returns_default(self, tmp_path):
        assert file_io.load_json_data(str(tmp_path / "nope.json"), default=[]) == []

    def test_load_json_data_corrupt_file_returns_default(self, tmp_path):
        path = tmp_path / "data.json"
        path.write_text("[{", encoding="utf-8")

        assert file_io.load_json_data(str(path), default=[]) == []
        assert list(tmp_path.glob("*.corrupt-*")) != []

    def test_save_json_data_failure_keeps_old_content(self, tmp_path):
        path = str(tmp_path / "data.json")
        file_io.save_json_data({"old": True}, path)

        assert file_io.save_json_data({"x": float("nan")}, path) is False
        assert file_io.load_json_data(path, default=None) == {"old": True}

    def test_load_json_data_missing_required_fields_returns_default(self, tmp_path):
        path = tmp_path / "data.json"
        path.write_text('{"other": 1}', encoding="utf-8")

        result = file_io.load_json_data(str(path), default={}, required_fields=["unit"])
        assert result == {}

    def test_normalize_measurement_data_skips_non_dict_items(self):
        data = [{"name": "a", "value": "2.5"}, "junk", {"name": "b"}]
        assert file_io.normalize_measurement_data(data) == [
            {"name": "a", "value": 2.5, "group": "Default"}
        ]

    def test_normalize_measurement_data_converts_old_dict_format(self):
        assert file_io.normalize_measurement_data({"a": 1, "b": "x"}) == [
            {"name": "a", "value": 1.0, "group": "Default"},
            {"name": "b", "value": 0.0, "group": "Default"},
        ]
