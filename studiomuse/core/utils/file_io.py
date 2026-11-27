"""Backward-compatible JSON file I/O for StudioMuse.

Thin delegators over :mod:`core.storage`: paths come from
:class:`~core.storage.user_data_directory.UserDataDirectory` (user data
outside the plug-ins folder) and reads/writes from
:class:`~core.storage.json_file_store.JsonFileStore` (atomic writes,
corrupt files moved aside). Existing callers keep the same signatures.
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.storage.json_file_store import JsonFileStore, JsonSaveError
from core.storage.user_data_directory import UserDataDirectory

logger = logging.getLogger("file_io")

_MISSING = object()


def get_plugin_storage_path(sub_path: str = "", plugin_name: Optional[str] = None) -> str:
    """
    Get the standardized storage path for plugin user data.

    Paths live under ``<GIMP user dir>/studiomuse/`` (not ``plug-ins/``),
    so installers that replace the plug-in folder never touch user data.

    Args:
        sub_path: Optional relative path within the plugin directory
        plugin_name: Optional plugin name for plugin-specific storage

    Returns:
        Absolute path to the requested storage location
    """
    return str(UserDataDirectory.for_gimp().path_for(sub_path, plugin_name))


def save_json_data(
    data: Any,
    file_path: str,
    create_dirs: bool = True,
    indent: Optional[int] = None
) -> bool:
    """
    Save JSON-serializable data to a file atomically.

    The write goes through a temp file, so a serialization or disk error
    leaves the previous file content intact.

    Args:
        data: Any JSON-serializable data (dict, list, etc.)
        file_path: Full path to the target JSON file
        create_dirs: Whether to create parent directories if they don't exist
        indent: Number of spaces for pretty-printing (None for compact JSON)

    Returns:
        True if save was successful, False otherwise
    """
    path = Path(file_path)
    if not create_dirs and not path.parent.is_dir():
        logger.error("Directory does not exist and create_dirs is False: %s", path.parent)
        return False

    try:
        JsonFileStore().save(path, data, indent=indent)
        logger.info("Data successfully saved to %s", file_path)
        return True
    except JsonSaveError as error:
        logger.error("Error saving data to %s: %s", file_path, error)
        return False


def load_json_data(
    file_path: str,
    default: Any = None,
    required_fields: Optional[List[str]] = None
) -> Any:
    """
    Load and validate JSON data from a file with consistent error handling.

    A missing file, a corrupt file (which is moved aside to a
    ``.corrupt-`` sibling), or data missing any of ``required_fields``
    yields ``default``.

    Args:
        file_path: Path to the JSON file
        default: Value to return if file doesn't exist or has errors
        required_fields: Optional list of field names that must exist in the data

    Returns:
        Loaded data structure or default value if loading fails or validation fails
    """
    try:
        data = JsonFileStore().load(Path(file_path), default=_MISSING)
    except OSError as error:
        logger.error("Error loading data from %s: %s", file_path, error)
        return default

    if data is _MISSING:
        return default

    if required_fields:
        try:
            missing_fields = [field for field in required_fields if field not in data]
        except TypeError:
            logger.warning("Data in %s does not support field checks", file_path)
            return default
        if missing_fields:
            logger.warning(f"Missing required fields in {file_path}: {missing_fields}")
            return default

    return data


def normalize_measurement_data(data: Any) -> List[Dict[str, Any]]:
    """
    Normalize measurement data to a consistent format.
    Handles both list format and dictionary format for backward compatibility.

    Args:
        data: Raw data loaded from a measurements file

    Returns:
        List of measurement dictionaries with normalized format
    """
    if isinstance(data, list):
        # Ensure all items have required fields
        normalized_data = []
        for item in data:
            if not isinstance(item, dict) or 'name' not in item or 'value' not in item:
                continue

            # Create a normalized copy
            normalized_item = dict(item)

            # Ensure values are floats
            try:
                normalized_item['value'] = float(normalized_item['value'])
            except (ValueError, TypeError):
                normalized_item['value'] = 0.0

            # Add group if missing
            if 'group' not in normalized_item:
                normalized_item['group'] = 'Default'

            normalized_data.append(normalized_item)

        return normalized_data

    if isinstance(data, dict):
        # Convert old format (dictionary) to list format
        result = []
        for name, value in data.items():
            try:
                result.append({
                    'name': name,
                    'value': float(value),
                    'group': 'Default'
                })
            except (ValueError, TypeError):
                result.append({
                    'name': name,
                    'value': 0.0,
                    'group': 'Default'
                })
        return result

    return []
