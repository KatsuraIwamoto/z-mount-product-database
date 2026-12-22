"""Checks for source JSON formatting."""

from __future__ import annotations

import json
from pathlib import Path

from tools.format_json import format_repository_json


def test_format_repository_json_includes_schemas_and_excludes_generated_files(
    tmp_path: Path,
) -> None:
    """Check that formatting updates source JSON and leaves the generated JSON text unchanged.

    The first check lists all three sources. Their text still matches the original
    after newline normalization. A second check after formatting finds no differences.

    Args:
        tmp_path: Empty directory for source files and a generated distribution.

    Raises:
        OSError: Setup, comparison, or cleanup failed. Partial files may remain under tmp_path.
        RepositoryError: A source fixture could not be read as JSON.
        GenerationError: Staging or replacing a source fixture failed.
    """
    source_paths = [
        tmp_path / "data/record.json",
        tmp_path / "schemas/example.schema.json",
        tmp_path / "tools/example.json",
    ]
    generated_path = tmp_path / "dist/generated.json"
    unformatted = '{"label":"日本語","items":[1,2]}\n'
    for path in (*source_paths, generated_path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(unformatted, encoding="utf-8")

    expected_changes = [path.relative_to(tmp_path) for path in source_paths]
    assert format_repository_json(tmp_path, check=True) == expected_changes
    assert all(path.read_text(encoding="utf-8") == unformatted for path in source_paths)

    assert format_repository_json(tmp_path) == expected_changes
    formatted = json.dumps(json.loads(unformatted), ensure_ascii=False, indent=2) + "\n"
    assert all(path.read_text(encoding="utf-8") == formatted for path in source_paths)
    assert generated_path.read_text(encoding="utf-8") == unformatted
    assert format_repository_json(tmp_path, check=True) == []
