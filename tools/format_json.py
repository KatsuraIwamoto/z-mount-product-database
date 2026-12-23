"""Format repository-owned source JSON files."""

from __future__ import annotations

import argparse
import os
import stat
import sys
from pathlib import Path

from z_mount_product_database.generation import GenerationError, _json_bytes, _write_transaction
from z_mount_product_database.repository import RepositoryError, load_json

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIRECTORIES = ("config", "data", "research", "schemas", "tools")


def source_json_paths(root: Path) -> list[Path]:
    """Find source JSON files in the configured directories, excluding distribution output.

    Skip missing directories and nested links. Reject links at the start of a
    scan because opening a directory by name follows them.

    Args:
        root: Repository directory to resolve before scanning.

    Returns:
        Sorted absolute paths to regular JSON files that are not symlinks, or an empty list.

    Raises:
        RepositoryError: A configured directory is a symbolic link or junction.
        OSError: A path could not be resolved, inspected, or scanned.
    """
    root = root.resolve()
    paths: list[Path] = []
    pending: list[Path] = []
    for name in SOURCE_DIRECTORIES:
        directory = root / name
        try:
            mode = directory.lstat().st_mode
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(mode) or directory.is_junction():
            raise RepositoryError(f"{name}: cannot scan a linked source directory")
        pending.append(directory)

    # Path.walk can treat a directory as a file if the entry type check fails.
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                if entry.is_dir(follow_symlinks=False) and not entry.is_junction():
                    pending.append(Path(entry.path))
                elif entry.name.endswith(".json") and entry.is_file(follow_symlinks=False):
                    paths.append(Path(entry.path))
    return sorted(paths)


def format_repository_json(root: Path, *, check: bool = False) -> list[Path]:
    """Compare source JSON with the repository format before writing any changes.

    Each replacement keeps the source file's permission bits.

    Args:
        root: Repository containing the source files.
        check: If True, report differences without writing. Defaults to applying changes.

    Returns:
        Relative paths that differed before the run, or an empty list if already formatted.

    Raises:
        RepositoryError: A source directory is a link or an input could
            not be read or decoded. No files have been replaced.
        RecursionError: JSON nesting exceeded the decoder or encoder limit.
        UnicodeEncodeError: A decoded string cannot be written as UTF-8.
        GenerationError: A destination was unsafe or a write failed. The error
            includes any restoration and temporary file cleanup failures.
        OSError: Path resolution, scanning, or comparison failed before writing.
        KeyboardInterrupt: An interruption during replacement triggers rollback.
    """
    root = root.resolve()
    changes: dict[Path, bytes] = {}
    for path in source_json_paths(root):
        formatted = _json_bytes(load_json(path))
        if path.read_bytes() != formatted:
            changes[path.relative_to(root)] = formatted
    if changes and not check:
        _write_transaction(root, changes, preserve_mode=True)
    return list(changes)


def main() -> None:
    """Format source JSON or list the files that would change with --check.

    Raises:
        SystemExit: Argument parsing stopped, --check found differences, or a file
            operation failed. Differences and file errors are reported on stderr.
        RecursionError: An input exceeds the JSON nesting limit.
        UnicodeEncodeError: A string cannot be encoded as UTF-8 before writing.
        KeyboardInterrupt: An interruption during replacement triggers rollback.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="report differences without writing")
    arguments = parser.parse_args()
    try:
        changed = format_repository_json(ROOT, check=arguments.check)
    except (GenerationError, RepositoryError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1) from None

    if not changed:
        print("JSON formatting is current.")
        return

    output = sys.stderr if arguments.check else sys.stdout
    action = "would reformat" if arguments.check else "formatted"
    for path in changed:
        print(f"{action}: {path}", file=output)
    if arguments.check:
        print(f"{len(changed)} JSON file(s) require formatting.", file=sys.stderr)
        raise SystemExit(1)
    print(f"Formatted {len(changed)} JSON file(s).")


if __name__ == "__main__":
    main()
