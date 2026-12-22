"""Remove repository-generated files and local tool caches."""

from __future__ import annotations

import shutil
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
        OSError: Path resolution or deletion failed. A directory may be partially removed.
    """
    root = root.resolve()
    removed: list[Path] = []

    targets = [root / name for name in PATHS]
    for directory, subdirs, files in root.walk():
        # uv keeps installed packages and their bytecode inside the repository.
        subdirs[:] = [name for name in subdirs if name not in {".venv", ".git"}]
        if "__pycache__" in subdirs:
            subdirs.remove("__pycache__")
            targets.append(directory / "__pycache__")
        targets.extend(directory / name for name in files if name.endswith((".pyc", ".pyo")))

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
        RuntimeError: A target resolves outside the repository. Earlier deletions stand.
        OSError: Cleanup failed. Files already deleted are not restored.
    """
    removed = clean()
    if removed:
        print(f"Removed {len(removed)} disposable path(s).")
    else:
        print("Nothing to clean.")


if __name__ == "__main__":
    main()
