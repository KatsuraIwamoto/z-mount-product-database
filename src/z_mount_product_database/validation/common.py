"""Format repository-relative diagnostics and check the type of decoded JSON documents."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from z_mount_product_database.repository import JsonObject, RepositoryError


@dataclass(frozen=True, order=True)
class Diagnostic:
    """Describe one validation failure at a repository path or field.

    Attributes:
        path: Repository-relative file or directory, optionally followed by a field path.
        message: Reason the value or file failed validation.
    """

    path: str
    message: str

    def __str__(self) -> str:
        """Format the location and reason for the CLI and review catalog.

        Returns:
            The path and message separated by a colon and a space.
        """
        return f"{self.path}: {self.message}"


def _relative(root: Path, path: Path) -> str:
    """Format a diagnostic path consistently across operating systems.

    Args:
        root: Repository root to remove from the path.
        path: File or directory under the root.

    Returns:
        The repository-relative path with forward slashes.

    Raises:
        ValueError: The path is outside the root or uses a different anchor.
    """
    return path.relative_to(root).as_posix()


def _json_object(value: Any, path: str) -> JsonObject:
    """Require an object at the root of a decoded JSON document.

    Args:
        value: Decoded JSON value.
        path: File name to identify in the error message.

    Returns:
        The original dictionary without copying or modifying it.

    Raises:
        RepositoryError: The top-level value is not an object.
    """
    if not isinstance(value, dict):
        message = f"{path} must contain a JSON object"
        raise RepositoryError(message)
    return cast("JsonObject", value)
