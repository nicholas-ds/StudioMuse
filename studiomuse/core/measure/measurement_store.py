"""Storage and pure edits for saved measurement collections.

All file access goes through ``JsonFileStore``, so a crash mid-write keeps
the previous file and a corrupt file is moved aside instead of being
silently overwritten by the next save (review 04 bug 4). The edit helpers
return new collections and never mutate their input; removal matches by
object identity so two rows with the same name and value can no longer be
deleted together (review 04 bug 14).
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from core.models.measurement_models import Measurement, MeasurementCollection
from core.storage.json_file_store import JsonFileStore
from core.storage.user_data_directory import UserDataDirectory

SAVED_DIMENSIONS_SUB_PATH = "data/tools/structure/saved_dimensions.json"


class MeasurementEdits:
    """Pure collection edits that return new collections."""

    @staticmethod
    def remove(
        collection: MeasurementCollection, target: Measurement
    ) -> MeasurementCollection:
        """Copy ``collection`` without the one measurement that ``is`` ``target``."""
        kept = [m for m in collection.measurements if m is not target]
        return replace(collection, measurements=kept)

    @staticmethod
    def rename(
        collection: MeasurementCollection, target: Measurement, new_name: str
    ) -> MeasurementCollection:
        """Copy ``collection`` with only the measurement that ``is`` ``target`` renamed."""
        renamed = [
            replace(m, name=new_name) if m is target else m
            for m in collection.measurements
        ]
        return replace(collection, measurements=renamed)


class MeasurementStore:
    """Load and save the saved-dimensions JSON for one collection."""

    def __init__(self, path: Path, json_store: JsonFileStore) -> None:
        self.path = path
        self._json_store = json_store

    def load(self) -> MeasurementCollection:
        """Return the saved collection; missing or corrupt data gives an empty one."""
        raw = self._json_store.load(self.path, default=[])
        if not isinstance(raw, (dict, list)):
            return MeasurementCollection(name="Imported Measurements")
        return MeasurementCollection.from_dict(raw)

    def save(self, collection: MeasurementCollection) -> None:
        """Write ``collection`` atomically; raises JsonSaveError on failure."""
        self._json_store.save(self.path, collection.to_dict(), indent=2)

    @classmethod
    def for_gimp(cls) -> "MeasurementStore":
        """Store at the GIMP user data path; legacy files migrate on first use."""
        path = UserDataDirectory.for_gimp().path_for(SAVED_DIMENSIONS_SUB_PATH)
        return cls(path, JsonFileStore())
