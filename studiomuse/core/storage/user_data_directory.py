"""User data location outside the plug-ins folder.

User data must live under ``<GIMP user dir>/studiomuse/`` so that
reinstalling or deleting the plug-in folder never removes user files
(review 02 H2, review 05 B2). Data written before this change lived in
``<GIMP user dir>/plug-ins/<plugin_name>/``; the first access to the
matching new path copies it over. The legacy copy is never deleted.
"""

import shutil
from pathlib import Path
from typing import Optional


class UserDataDirectory:
    """Resolve user data paths under the StudioMuse data root, with legacy migration."""

    def __init__(self, root: Path, legacy_root: Path) -> None:
        self.root = root
        self.legacy_root = legacy_root

    def path_for(self, sub_path: str, plugin_name: Optional[str] = None) -> Path:
        """Return the user data path for ``sub_path``, migrating legacy data on first use.

        ``plugin_name`` of None or "studiomuse" maps directly under the data root;
        any other plugin gets its own folder. When the target does not exist yet
        and the corresponding legacy path does, the legacy file or directory is
        copied to the target (the legacy copy is kept).
        """
        target = self._resolve(self.root, sub_path, plugin_name)
        legacy = self.legacy_root / (plugin_name or "studiomuse") / sub_path
        if self._should_migrate(sub_path, plugin_name, target, legacy):
            self._copy_legacy(legacy, target)
        return target

    @classmethod
    def for_gimp(cls) -> "UserDataDirectory":
        """Build the directory for the running GIMP instance (imports Gimp lazily)."""
        from gi.repository import Gimp

        user_dir = Path(Gimp.directory())
        return cls(user_dir / "studiomuse", user_dir / "plug-ins")

    @staticmethod
    def _resolve(base: Path, sub_path: str, plugin_name: Optional[str]) -> Path:
        if plugin_name is None or plugin_name == "studiomuse":
            return base / sub_path
        return base / plugin_name / sub_path

    @staticmethod
    def _should_migrate(
        sub_path: str, plugin_name: Optional[str], target: Path, legacy: Path
    ) -> bool:
        # An empty sub_path with plugin_name None or "studiomuse" addresses the
        # data root itself; its legacy twin is the plug-in code folder, which
        # must never be copied into the data directory.
        if not sub_path and (plugin_name is None or plugin_name == "studiomuse"):
            return False
        return not target.exists() and legacy.exists()

    @staticmethod
    def _copy_legacy(legacy: Path, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        if legacy.is_dir():
            shutil.copytree(legacy, target)
        else:
            shutil.copy2(legacy, target)
