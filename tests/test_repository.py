"""Check JSON loading and the order of source and generated artifact validation."""

from __future__ import annotations

import shutil
import subprocess
import sysconfig
from pathlib import Path
from unittest.mock import patch

import pytest

from tests.helpers import ROOT, copy_repository_metadata
from z_mount_product_database.repository import RepositoryError, load_json
from z_mount_product_database.validation import Diagnostic, validate_repository


def test_repository_is_valid() -> None:
    """Require the validation command to accept all sources and committed artifacts.

    Raises:
        OSError: The installed command could not start.
        AssertionError: The current Python environment lacks the command or validation failed.
    """
    # An editor can run the virtual environment's Python without activating it in the shell.
    command = shutil.which("zproduct-validate", path=sysconfig.get_path("scripts"))
    assert command is not None, "zproduct-validate is missing from this Python environment"
    result = subprocess.run([command], cwd=ROOT)
    assert result.returncode == 0


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ('{"value": 1, "value": 2}', "duplicate JSON object key 'value'"),
        ('{"value": NaN}', "non-finite JSON number 'NaN'"),
        ('{"value": Infinity}', "non-finite JSON number 'Infinity'"),
        ('{"value": -Infinity}', "non-finite JSON number '-Infinity'"),
    ],
)
def test_json_loader_rejects_ambiguous_values(
    tmp_path: Path,
    content: str,
    message: str,
) -> None:
    """Reject duplicate keys and the NaN, Infinity, and -Infinity tokens in JSON input.

    Args:
        tmp_path: Empty directory supplied by pytest.
        content: JSON text with a duplicate key or a nonstandard numeric token.
        message: Expected error message pattern.

    Raises:
        OSError: Writing the fixture failed and may have left a partial file.
    """
    path = tmp_path / "invalid.json"
    path.write_text(content)
    with pytest.raises(RepositoryError, match=message):
        load_json(path)


def test_generated_comparison_waits_for_source_validation(tmp_path: Path) -> None:
    """Skip artifact comparison when a registry refers to an unused mount.

    Args:
        tmp_path: Empty repository directory supplied by pytest.

    Raises:
        OSError: Copying schemas, configuration, or registries left an incomplete fixture.
        RepositoryError: A copied input could not be read as a JSON object.
        Unresolvable: A reference in a copied registry schema cannot be resolved.
    """
    # Without records or research, even the required Nikon Z mount is unused.
    copy_repository_metadata(tmp_path)

    with patch("z_mount_product_database.validation._generated_diagnostics") as compare:
        diagnostics = validate_repository(tmp_path)

    compare.assert_not_called()
    expected = Diagnostic(
        "data/mount-system-registry.json/mountSystems", "unused mount-system ID 'nikon-z'"
    )
    assert expected in diagnostics
