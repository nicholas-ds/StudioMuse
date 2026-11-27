"""Tests for palette types, reply mapping, the physical palette store and
the GIMP palette reader's pure decoding (no gi imports)."""

import struct

import pytest

from core.models.color_models import RgbColor
from core.palette.gimp_palette_reader import GimpPaletteReader
from core.palette.palette_types import (
    MappingEntry,
    PaletteColor,
    PhysicalPaletteDraft,
)
from core.palette.physical_palette_store import (
    PaletteNotFoundError,
    PhysicalPaletteStore,
)
from core.palette.reply_mapping import ReplyMapper
from core.storage.json_file_store import JsonFileStore


def make_originals() -> tuple[PaletteColor, ...]:
    return (
        PaletteColor("Color 1", RgbColor(0.1, 0.2, 0.3)),
        PaletteColor("Color 2", RgbColor(0.5, 0.25, 1.0)),
    )


def make_store(tmp_path) -> PhysicalPaletteStore:
    return PhysicalPaletteStore(tmp_path / "physical_palettes", JsonFileStore())


class TestMapMappings:
    def test_original_color_wins_over_reply_rgb_color(self):
        mappings = [
            {
                "gimp_color_name": "Color 2",
                "rgb_color": "rgb(0.9, 0.9, 0.9)",
                "physical_color_name": "Ultramarine",
                "mixing_suggestions": "mix with white",
            }
        ]

        entries = ReplyMapper().map_mappings(mappings, make_originals())

        assert entries == (
            MappingEntry(
                "Color 2", RgbColor(0.5, 0.25, 1.0), "Ultramarine", "mix with white"
            ),
        )

    def test_unknown_name_falls_back_to_reply_rgb_color(self):
        mappings = [{"gimp_color_name": "Color 9", "rgb_color": "rgb(0.1, 0.2, 0.3)"}]

        entries = ReplyMapper().map_mappings(mappings, make_originals())

        assert entries == (
            MappingEntry("Color 9", RgbColor(0.1, 0.2, 0.3), "", ""),
        )

    def test_bad_rgb_color_without_original_becomes_none(self):
        mappings = [{"gimp_color_name": "Color 9", "rgb_color": "N/A"}]

        entries = ReplyMapper().map_mappings(mappings, make_originals())

        assert entries == (MappingEntry("Color 9", None, "", ""),)

    def test_missing_text_fields_become_empty(self):
        entries = ReplyMapper().map_mappings([{}], ())

        assert entries == (MappingEntry("", None, "", ""),)

    def test_each_reply_entry_maps_to_one_row(self):
        mappings = [
            {"gimp_color_name": "Color 1", "physical_color_name": "Burnt Sienna"},
            {"gimp_color_name": "Color 2", "physical_color_name": "Ultramarine"},
        ]

        entries = ReplyMapper().map_mappings(mappings, make_originals())

        assert [entry.gimp_color_name for entry in entries] == [
            "Color 1",
            "Color 2",
        ]
        assert entries[0].color == RgbColor(0.1, 0.2, 0.3)
        assert entries[1].color == RgbColor(0.5, 0.25, 1.0)


class TestMapPalette:
    def test_maps_palette_object_with_null_piece_count_and_notes(self):
        palette = {
            "set_name": "Mont Marte 52 Piece Oil Pastel Kit",
            "colors": ["Ultramarine", "Burnt Sienna"],
            "piece_count": None,
            "additional_notes": "soft pastels, chalky blues",
        }

        draft = ReplyMapper().map_palette(palette)

        assert draft == PhysicalPaletteDraft(
            "Mont Marte 52 Piece Oil Pastel Kit",
            ("Ultramarine", "Burnt Sienna"),
            None,
            "soft pastels, chalky blues",
        )

    def test_missing_fields_fall_back_to_empty(self):
        draft = ReplyMapper().map_palette({"set_name": "Kit", "colors": ["Red"]})

        assert draft == PhysicalPaletteDraft("Kit", ("Red",), None, "")


class TestFileNameFor:
    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("Mont Marte 52/24: Soft", "Mont_Marte_5224_Soft.json"),
            ("..\\evil", "evil.json"),
            ("", "palette.json"),
            ("...", "palette.json"),
            ("Plain-Name_2", "Plain-Name_2.json"),
            ("  spaced   out  ", "spaced_out.json"),
        ],
    )
    def test_sanitizes_names(self, name, expected):
        assert PhysicalPaletteStore.file_name_for(name) == expected


class TestPhysicalPaletteStore:
    def test_save_list_load_round_trip(self, tmp_path):
        store = make_store(tmp_path)
        draft = PhysicalPaletteDraft(
            "Mont Marte 52/24: Soft", ("Ultramarine", "Burnt Sienna"), 52, "note"
        )

        saved = store.save(draft)

        assert saved == tmp_path / "physical_palettes" / "Mont_Marte_5224_Soft.json"
        assert saved.exists()
        assert (tmp_path / "physical_palettes") in saved.parents
        assert store.list_names() == ("Mont Marte 52/24: Soft",)
        assert store.load_color_names("Mont Marte 52/24: Soft") == (
            "Ultramarine",
            "Burnt Sienna",
        )
        assert saved.read_text(encoding="utf-8") == (
            '{"name": "Mont Marte 52/24: Soft", "colors": '
            '["Ultramarine", "Burnt Sienna"], "piece_count": 52, "notes": "note"}'
        )

    def test_list_names_is_sorted_and_uses_stem_when_name_missing(self, tmp_path):
        store = make_store(tmp_path)
        directory = tmp_path / "physical_palettes"
        directory.mkdir(parents=True)
        (directory / "b.json").write_text('{"colors": ["x"]}', encoding="utf-8")
        store.save(PhysicalPaletteDraft("Alpha", ("Red",), None, ""))

        assert store.list_names() == ("Alpha", "b")

    def test_unreadable_file_is_skipped_by_list_names(self, tmp_path):
        store = make_store(tmp_path)
        directory = tmp_path / "physical_palettes"
        directory.mkdir(parents=True)
        (directory / "broken.json").write_text("[{", encoding="utf-8")
        store.save(PhysicalPaletteDraft("Alpha", ("Red",), None, ""))

        assert store.list_names() == ("Alpha",)

    def test_old_dict_color_entries_load_by_name(self, tmp_path):
        store = make_store(tmp_path)
        directory = tmp_path / "physical_palettes"
        directory.mkdir(parents=True)
        (directory / "old.json").write_text(
            '{"name": "Old Kit", "colors": [{"name": "Red"}, {"name": "Blue"}]}',
            encoding="utf-8",
        )

        assert store.load_color_names("Old Kit") == ("Red", "Blue")

    def test_unknown_name_raises_palette_not_found_error(self, tmp_path):
        store = make_store(tmp_path)
        store.save(PhysicalPaletteDraft("Kit", ("Red",), None, ""))

        with pytest.raises(PaletteNotFoundError) as raised:
            store.load_color_names("Missing")

        assert str(raised.value) == "Missing"


class TestDecodeSrgbDoubles:
    def test_reads_three_channels_and_ignores_alpha(self):
        data = struct.pack("<4d", 0.5, 0.25, 1.0, 1.0)

        assert GimpPaletteReader.decode_srgb_doubles(data) == RgbColor(0.5, 0.25, 1.0)

    def test_reads_little_endian_bytes(self):
        data = struct.pack("<4d", 1.0, 0.0, 0.5, 0.0)

        color = GimpPaletteReader.decode_srgb_doubles(data)

        assert (color.r, color.g, color.b) == (1.0, 0.0, 0.5)
