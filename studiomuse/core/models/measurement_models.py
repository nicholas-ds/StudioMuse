"""Data models for measurement and proportion tools."""
from datetime import datetime
import json
import logging
import math
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

_LOGGER = logging.getLogger(__name__)


class MeasurementLoadError(ValueError):
    """Raised when measurement JSON text cannot be parsed."""


@dataclass
class Measurement:
    """Model for a single measurement with metadata."""
    name: str
    value: float
    unit: str = "cm"
    group: str = "Default"
    visible: bool = True
    color: str = "#FFFFFF"
    notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> Optional["Measurement"]:
        """Create a Measurement from a dictionary, or None for an unusable value.

        A "value" that is not a finite number (for example "abc", None, "nan"
        or "inf") returns None instead of raising, so one bad row cannot crash
        loading a whole file.
        """
        raw_value = data.get("value", 0.0)
        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            _LOGGER.warning(
                "Skipping measurement %r: value %r is not a number",
                data.get("name"), raw_value,
            )
            return None
        if not math.isfinite(value):
            _LOGGER.warning(
                "Skipping measurement %r: value %r is not finite",
                data.get("name"), raw_value,
            )
            return None
        return cls(
            name=data.get("name", "Unnamed"),
            value=value,
            unit=data.get("unit", "cm"),
            group=data.get("group", "Default"),
            visible=data.get("visible", True),
            color=data.get("color", "#FFFFFF"),
            notes=data.get("notes")
        )

@dataclass
class MeasurementCollection:
    """Model for a collection of related measurements."""
    name: str
    measurements: List[Measurement] = field(default_factory=list)
    description: Optional[str] = None
    created_date: str = field(default_factory=lambda: datetime.now().isoformat())
    version: str = "1.0.0"

    def add_measurement(self, measurement: Measurement) -> None:
        """Add a measurement to the collection."""
        self.measurements.append(measurement)

    def get_measurement_count(self) -> int:
        """Return the number of measurements in the collection."""
        return len(self.measurements)

    def get_groups(self) -> List[str]:
        """Get a unique list of measurement groups."""
        return sorted(list(set(m.group for m in self.measurements)))

    def get_measurements_by_group(self, group: str) -> List[Measurement]:
        """Get all measurements in a specific group."""
        return [m for m in self.measurements if m.group == group]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "measurements": [m.to_dict() for m in self.measurements],
            "description": self.description,
            "created_date": self.created_date,
            "version": self.version
        }

    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), indent=2)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MeasurementCollection":
        """Create a MeasurementCollection from a dictionary."""
        # Handle older format which was just a list of measurements
        if isinstance(data, list):
            return cls(
                name="Imported Measurements",
                measurements=_measurements_from(data),
            )

        # Handle collection format
        return cls(
            name=data.get("name", "Unknown"),
            measurements=_measurements_from(data.get("measurements", [])),
            description=data.get("description"),
            created_date=data.get("created_date", datetime.now().isoformat()),
            version=data.get("version", "1.0.0")
        )

    @classmethod
    def from_json(cls, json_str: str) -> "MeasurementCollection":
        """Create a MeasurementCollection from a JSON string.

        Raises MeasurementLoadError on invalid JSON instead of returning an
        empty collection, so a corrupt file is never overwritten by a save.
        """
        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as error:
            raise MeasurementLoadError(f"Invalid measurement JSON: {error}") from error
        if not isinstance(data, (dict, list)):
            raise MeasurementLoadError(
                f"Measurement JSON must be an object or a list, got {type(data).__name__}"
            )
        return cls.from_dict(data)


def _measurements_from(rows: List[Any]) -> List[Measurement]:
    """Parse measurement rows, skipping the ones with unusable values."""
    measurements = (Measurement.from_dict(row) for row in rows)
    return [measurement for measurement in measurements if measurement is not None]
