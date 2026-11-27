import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
BASH = shutil.which("bash")


@pytest.mark.skipif(BASH is None, reason="bash is not installed")
def test_dry_run_lists_only_the_allow_list(tmp_path: Path) -> None:
    destination = tmp_path / "plug-ins" / "studiomuse"
    result = subprocess.run(
        [BASH, str(REPO_ROOT / "scripts" / "install.sh"), "--dry-run"],
        env={**os.environ, "GIMP_PLUGIN_DIR": str(destination)},
        capture_output=True,
        text=True,
        check=True,
    )
    copied = {line.removeprefix("copy ") for line in result.stdout.splitlines() if line.startswith("copy ")}
    assert copied == {"studiomuse.py", "__init__.py", "app", "core", "gui", "tools", "ui"}
    assert not destination.exists()


def test_every_allow_listed_item_exists() -> None:
    items = ["studiomuse.py", "__init__.py", "app", "core", "gui", "tools", "ui"]
    missing = [item for item in items if not (REPO_ROOT / "studiomuse" / item).exists()]
    assert missing == []
