"""Z Mount product database path and JSON helpers."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

JsonObject = dict[str, Any]


class RepositoryError(Exception):
    """Raised when the repository cannot be read."""


def _object_without_duplicate_keys(pairs: list[tuple[str, Any]]) -> JsonObject:
    """Build a dictionary after the decoder has read all values in one JSON object.

    Args:
        pairs: Member names and decoded values in document order.

    Returns:
        A dictionary in the same order, including an empty dictionary for {}.

    Raises:
        ValueError: A repeated key would overwrite an earlier value in this dictionary.
    """
    result: JsonObject = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON object key {key!r}")
        result[key] = value
    return result


def _parse_json_float(value: str) -> float:
    """Decode a numeric token without turning a finite nonzero value into infinity or zero.

    Args:
        value: A decimal, exponent, or nonstandard constant from the JSON decoder.

    Returns:
        The finite floating-point value, including signed zero.

    Raises:
        ValueError: A non-finite constant, overflow, or underflow to zero stops decoding.
    """
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"non-finite JSON number {value!r}")
    if number == 0:
        # Exponent digits alone do not make a literal such as 0.0e-400 nonzero.
        significand = value.lower().partition("e")[0]
        if any(digit in significand for digit in "123456789"):
            raise ValueError(f"JSON number underflows to zero: {value!r}")
    return number


def find_repository_root(start: Path | None = None) -> Path:
    """Locate the nearest repository by its version configuration.

    Args:
        start: File or directory to resolve. Defaults to the working directory.

    Returns:
        The first directory on the way up that contains config/versions.json.

    Raises:
        OSError: The working directory or starting path cannot be resolved.
        RepositoryError: No version file was found at or above the starting point.
    """
    current = (start or Path.cwd()).resolve()
    if current.is_file():
        current = current.parent
    for candidate in (current, *current.parents):
        if (candidate / "config" / "versions.json").is_file():
            return candidate
    message = "could not find config/versions.json in this directory or its parents"
    raise RepositoryError(message)


def load_json(path: Path) -> Any:
    """Decode a UTF-8 JSON document and identify the input file on failure.

    Args:
        path: JSON file to read.

    Returns:
        The decoded value, including None for a top-level null. No schema is applied.

    Raises:
        RepositoryError: Reading or decoding failed, including duplicate keys,
            non-finite numbers, and numbers that underflow to zero.
        RecursionError: The document exceeds the decoder's nesting limit.
    """
    try:
        with path.open(encoding="utf-8") as stream:
            return json.load(
                stream,
                object_pairs_hook=_object_without_duplicate_keys,
                parse_constant=_parse_json_float,
                parse_float=_parse_json_float,
            )
    except (OSError, json.JSONDecodeError, ValueError) as error:
        message = f"{path}: {error}"
        raise RepositoryError(message) from error


def record_paths(root: Path) -> list[Path]:
    """Find canonical lens, teleconverter, and pinhole records.

    Args:
        root: Repository root containing data/records/lenses.

    Returns:
        Sorted JSON paths one brand directory below lenses, or an empty list.
    """
    return sorted((root / "data" / "records" / "lenses").glob("*/*.json"))


def adapter_record_paths(root: Path) -> list[Path]:
    """Find canonical mount adapter records.

    Args:
        root: Repository root containing data/records/adapters.

    Returns:
        Sorted JSON paths one brand directory below adapters, or an empty list.
    """
    return sorted((root / "data" / "records" / "adapters").glob("*/*.json"))
