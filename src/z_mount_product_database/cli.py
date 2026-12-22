"""Command-line entry points for repository generation and validation."""

from __future__ import annotations

import sys

from z_mount_product_database.generation import GenerationError, generate
from z_mount_product_database.repository import RepositoryError, find_repository_root
from z_mount_product_database.validation import validate_repository


def generate_main() -> None:
    """Validate the source data and report how many public files were generated.

    Existing outputs may be stale, so only the inputs are checked before generation.
    All three distributions must pass schema validation before file replacement begins.

    Raises:
        SystemExit: Exit 1 after printing a repository error, validation diagnostics,
            or a generation error. Failed replacements trigger rollback.
        OSError: Directory comparison, rollback, or cleanup failed. Output files
            or temporary files may remain after a failed rollback or cleanup.
        ValueError: A schema URI cannot be parsed or a value cannot be encoded.
        TypeError: Validation encountered an unsupported field structure.
        AttributeError: A null property schema interrupts validation before the
            command can print diagnostics or write any output files.
        Unresolvable: A reference needed for validation cannot be resolved.
        UnknownType: A schema uses an unsupported type name.
        KeyboardInterrupt: An interruption during replacement triggers rollback.
    """
    try:
        root = find_repository_root()
        diagnostics = validate_repository(root, include_generated=False)
        if diagnostics:
            raise GenerationError("\n".join(str(diagnostic) for diagnostic in diagnostics))
        outputs = generate(root)
    except (GenerationError, RepositoryError) as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1) from None
    print(f"Generated {len(outputs)} artifact(s).")


def validate_main() -> None:
    """Check inputs and committed outputs, printing diagnostics and their count on failure.

    Raises:
        SystemExit: Exit 1 after reporting a repository error or validation failures.
        OSError: A dataset directory comparison or a committed file read failed.
        GenerationError: The expected distribution content could not be hashed.
        Unresolvable: A reference needed for validation cannot be resolved.
        UnknownType: A schema uses an unsupported type name.
        ValueError: A schema URI cannot be parsed.
        TypeError: Validation encountered an unsupported field structure.
        AttributeError: A null property schema interrupts validation before the
            command can print the diagnostics it has collected.
    """
    try:
        root = find_repository_root()
        diagnostics = validate_repository(root)
    except RepositoryError as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1) from None
    if diagnostics:
        for diagnostic in diagnostics:
            print(f"error: {diagnostic}", file=sys.stderr)
        print(f"{len(diagnostics)} validation error(s)", file=sys.stderr)
        raise SystemExit(1)
    print("Validation passed.")
