"""Load repository JSON and prepare isolated inputs for contract tests."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, cast

from z_mount_product_database.repository import load_json

ROOT = Path(__file__).resolve().parents[1]


def _object(path: Path) -> dict[str, Any]:
    """Use the repository JSON reader and skip schema validation.

    Args:
        path: Path to the JSON file.

    Returns:
        The decoded object.

    Raises:
        RepositoryError: The file could not be read or decoded as JSON.
        AssertionError: The decoded value is not an object.
    """
    value = load_json(path)
    assert isinstance(value, dict)
    return cast("dict[str, Any]", value)


def copy_repository_metadata(root: Path) -> None:
    """Copy the schemas, version file, and registries for a small repository test.

    Args:
        root: Empty temporary directory that will contain the copied files.

    Raises:
        OSError: Copying failed and may have left partial files under root.
    """
    shutil.copytree(ROOT / "schemas", root / "schemas")
    (root / "config").mkdir()
    shutil.copyfile(ROOT / "config/versions.json", root / "config/versions.json")
    (root / "data").mkdir()
    for name in ("mount-system-registry.json", "product-manufacturer-brand-registry.json"):
        shutil.copyfile(ROOT / "data" / name, root / "data" / name)
