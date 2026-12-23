"""Check JSON loading and the order of source and generated artifact validation."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import sysconfig
from pathlib import Path
from unittest.mock import patch

import pytest

from tests.helpers import ROOT, _object, copy_repository_metadata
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
        ('{"value": 1e400}', "non-finite JSON number '1e400'"),
        ('{"value": -1E400}', "non-finite JSON number '-1E400'"),
        ('{"value": 1e-400}', "underflow.*1e-400"),
        ('{"value": -1.5E-500}', "underflow.*-1.5E-500"),
    ],
)
def test_json_loader_rejects_ambiguous_values(
    tmp_path: Path,
    content: str,
    message: str,
) -> None:
    """Reject duplicate keys, non-finite numbers, and nonzero numbers that round to zero.

    Args:
        tmp_path: Empty directory supplied by pytest.
        content: JSON text with a duplicate key or an unsupported number.
        message: Expected error message pattern.

    Raises:
        OSError: Writing the fixture failed and may have left a partial file.
    """
    path = tmp_path / "invalid.json"
    path.write_text(content)
    with pytest.raises(RepositoryError, match=message):
        load_json(path)


def test_json_loader_accepts_zero_and_finite_extremes(tmp_path: Path) -> None:
    """Preserve the sign of floating-point zeros and accept very small and large finite values.

    Args:
        tmp_path: Temporary directory for the input document.

    Raises:
        OSError: Writing the input failed and may have left a partial file.
        RepositoryError: The input could not be read or decoded.
    """
    path = tmp_path / "numbers.json"
    path.write_text("[0.0, -0.00E-400, 5e-324, 1.79e308]", encoding="utf-8")
    values = load_json(path)
    assert values == [0.0, -0.0, 5e-324, 1.79e308]
    # Equality alone cannot distinguish the two signs of zero.
    assert math.copysign(1.0, values[0]) == 1.0
    assert math.copysign(1.0, values[1]) == -1.0


@pytest.mark.parametrize(
    "ref",
    [
        None,
        "#/description",
        "#/required",
        "#/default",
        "#/minProperties",
        "../adapters/adapter-full.schema.json#/title",
    ],
)
def test_invalid_referenced_schema_is_reported_before_record_validation(
    tmp_path: Path, ref: str | None
) -> None:
    """Report an invalid property schema or reference before applying it to a record.

    Args:
        tmp_path: Temporary repository for the broken schema and a lens record.
        ref: Reference to a non-schema value, or None for a literal null property schema.

    Raises:
        OSError: Preparing the temporary repository failed.
        RepositoryError: A copied input could not be read.
        KeyError: The product schema has no properties.
        AssertionError: The schema is not an object or validation failed to isolate its error.
    """
    copy_repository_metadata(tmp_path)
    # The record schema reaches the invalid property through a reference to the Full schema.
    schema_path = "schemas/lenses/product-full.schema.json"
    schema = _object(tmp_path / schema_path)
    schema["default"] = None
    schema["minProperties"] = 1
    schema["properties"]["id"] = {"$ref": ref} if ref is not None else None
    (tmp_path / schema_path).write_text(json.dumps(schema), encoding="utf-8")
    record = tmp_path / "data/records/lenses/example/a.json"
    record.parent.mkdir(parents=True)
    record.write_text('{"id": "a"}', encoding="utf-8")

    diagnostics = validate_repository(tmp_path)

    assert len(diagnostics) == 1
    assert diagnostics[0].path == schema_path
    assert "invalid Draft 2020-12 schema" in diagnostics[0].message
    assert (ref or "$.properties.id") in diagnostics[0].message


@pytest.mark.parametrize("dataset", ["lenses", "adapters"])
@pytest.mark.parametrize("linked_dataset", [False, True])
def test_linked_record_directory_reports_misplaced_files(
    tmp_path: Path, dataset: str, linked_dataset: bool
) -> None:
    """Report misplaced files and validate a record inside a linked brand directory.

    Args:
        tmp_path: Temporary repository containing the links and their targets.
        dataset: Product dataset containing the linked brand.
        linked_dataset: Whether the dataset directory is also a symbolic link.

    Raises:
        OSError: Preparing the temporary repository or creating the link failed.
        RepositoryError: A copied input could not be read.
        Unresolvable: A copied schema reference could not be resolved.
        AssertionError: Validation missed the record or reported incorrect layout violations.
    """
    copy_repository_metadata(tmp_path)
    directory = tmp_path / "data/records" / dataset
    directory.parent.mkdir(parents=True)
    if linked_dataset:
        target = tmp_path / "target"
        target.mkdir()
        directory.symlink_to(target, target_is_directory=True)
    else:
        directory.mkdir()
    brand = tmp_path / "brand"
    (brand / "extra").mkdir(parents=True)
    (directory / "example").symlink_to(brand, target_is_directory=True)
    (directory / "misplaced.json").write_text("{}", encoding="utf-8")
    (brand / "extra/nested.json").write_text("{}", encoding="utf-8")
    (brand / "a.json").write_text('{"id": "a"}', encoding="utf-8")

    diagnostics = validate_repository(tmp_path, include_generated=False)
    # A missing required field proves the loader still reads correctly placed records.
    assert any(
        error.path == f"data/records/{dataset}/example/a.json" and "$schema" in error.message
        for error in diagnostics
    )
    message = "records must be data/records/<lenses|adapters>/<brand-id>/<record-id>.json"
    assert [error.path for error in diagnostics if error.message == message] == [
        f"data/records/{dataset}/example/extra/nested.json",
        f"data/records/{dataset}/misplaced.json",
    ]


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
