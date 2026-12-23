"""Remove repository-generated files and local tool caches."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATHS = (
    "site",
    "build",
    "dist",
    "PRODUCTS.md",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".cache",
)


def _inside(root: Path, path: Path) -> bool:
    """Check containment after the caller has resolved symbolic links.

    Args:
        root: Resolved repository directory.
        path: Resolved cleanup target.

    Returns:
        True for the root itself or a descendant, otherwise False.
    """
    return path == root or root in path.parents


def clean(root: Path = ROOT) -> list[Path]:
    """Remove generated outputs, tool caches, and Python bytecode under the repository.

    Args:
        root: Directory to clean. Defaults to the repository containing this script.

    Returns:
        Paths removed in deletion order, or an empty list if nothing was removed.
        Bytecode discovery skips .git and .venv directories.

    Raises:
        RuntimeError: A target resolves outside the repository. Earlier deletions stand.
        OSError: A scan failure stops cleanup before deletion. Later path resolution
            or deletion errors can leave partially removed directories.
    """
    root = root.resolve()
    removed: list[Path] = []

    targets = [root / name for name in PATHS]
    # Path.walk can silently skip a subtree if it cannot determine an entry's type.
    pending = [root]
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                if entry.name in {".venv", ".git"}:
                    continue
                if entry.is_dir(follow_symlinks=False) and not entry.is_junction():
                    if entry.name == "__pycache__":
                        targets.append(Path(entry.path))
                    else:
                        pending.append(Path(entry.path))
                elif entry.name.endswith((".pyc", ".pyo")):
                    targets.append(Path(entry.path))

    # Remove deeper paths first so a parent cannot delete a pending child target.
    for target in sorted(set(targets), key=lambda path: len(path.parts), reverse=True):
        resolved = target.resolve()
        if not _inside(root, resolved):
            raise RuntimeError(f"Refusing to remove a path outside the repository: {target}")
        if target.is_dir():
            shutil.rmtree(target)
            removed.append(target)
        elif target.exists():
            target.unlink()
            removed.append(target)

    return removed


def main() -> None:
    """Run cleanup and print the number of paths removed or a message if none were found.

    Raises:
        SystemExit: Exit 1 after reporting an unsafe path or a file system error.
            A failed scan leaves files untouched. Earlier deletions stand if removal fails.
    """
    try:
        removed = clean()
    except (OSError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1) from None
    if removed:
        print(f"Removed {len(removed)} disposable path(s).")
    else:
        print("Nothing to clean.")


if __name__ == "__main__":
    main()
