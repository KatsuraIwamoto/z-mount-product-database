"""Safety checks for the explicit clean command."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from tools.clean import ROOT, clean, main


def test_clean_removes_only_disposable_paths(tmp_path: Path) -> None:
    """Check that cleanup removes outputs and caches and preserves source and .venv bytes.

    Args:
        tmp_path: Empty directory for a disposable repository and virtual environment.

    Raises:
        OSError: Setup or cleanup failed and may have left partial files under tmp_path.
        RuntimeError: A cleanup target resolved outside the temporary repository.
    """
    disposable = [
        tmp_path / "site/index.html",
        tmp_path / "build/package.whl",
        tmp_path / "dist/z-mount-lenses.full.json",
        tmp_path / "dist/z-mount-lenses.light.json",
        tmp_path / "dist/z-mount-adapters.full.json",
        tmp_path / "PRODUCTS.md",
        tmp_path / ".pytest_cache/state",
        tmp_path / "src/package/__pycache__/module.pyc",
        tmp_path / "tools/legacy.pyc",
    ]
    preserved = [
        tmp_path / "data/records/lenses/example/example.json",
        tmp_path / "data/records/adapters/example/example.json",
        tmp_path / "research/results/lenses/example/example.json",
        tmp_path / "research/results/adapters/example/example.json",
        tmp_path / "schemas/lenses/example.schema.json",
        tmp_path / "schemas/adapters/example.schema.json",
        tmp_path / "schemas/shared/example.schema.json",
        tmp_path / ".venv/lib/site-packages/package/__pycache__/module.pyc",
        tmp_path / ".venv/lib/site-packages/package/legacy.pyc",
    ]
    for path in (*disposable, *preserved):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("test", encoding="utf-8")

    clean(tmp_path)

    assert all(not path.exists() for path in disposable)
    assert all(path.read_bytes() == b"test" for path in preserved)


def test_clean_reports_scan_errors_before_removing_outputs(tmp_path: Path) -> None:
    """Leave existing outputs in place when the bytecode scan cannot finish.

    Args:
        tmp_path: Temporary repository containing a generated file.

    Raises:
        OSError: Setting up or reading the temporary output failed.
    """
    output = tmp_path / "PRODUCTS.md"
    output.write_bytes(b"original")
    # A permissions test based on chmod alone also depends on the test runner's privileges.
    with (
        patch("os.scandir", side_effect=PermissionError("cannot scan repository")),
        pytest.raises(PermissionError, match="cannot scan repository"),
    ):
        clean(tmp_path)
    assert output.read_bytes() == b"original"


def test_clean_stops_before_deletion_if_an_entry_cannot_be_classified(tmp_path: Path) -> None:
    """Keep the product list when a directory entry cannot be identified as a file or directory.

    Args:
        tmp_path: Temporary repository containing a generated product list.

    Raises:
        OSError: Creating or reading the temporary product list failed.
    """
    output = tmp_path / "PRODUCTS.md"
    output.write_bytes(b"original")
    entry = Mock()
    entry.name = "data"
    entry.is_dir.side_effect = PermissionError("cannot inspect data")
    with patch("os.scandir") as scan:
        scan.return_value.__enter__.return_value = [entry]
        with pytest.raises(PermissionError, match="cannot inspect data"):
            clean(tmp_path)
    assert output.read_bytes() == b"original"


def test_clean_command_finds_nothing_to_remove_on_second_run(tmp_path: Path) -> None:
    """Report an empty second cleanup without importing packages that create local bytecode.

    Args:
        tmp_path: Temporary repository for two separate invocations of the script.

    Raises:
        OSError: Setting up the temporary repository or starting Python failed.
        CalledProcessError: A cleanup command exited unsuccessfully.
    """
    tools = tmp_path / "tools"
    tools.mkdir()
    script = shutil.copyfile(ROOT / "tools/clean.py", tools / "clean.py")
    (tmp_path / "PRODUCTS.md").touch()
    # Isolate the script from the installed project and the user's Python environment.
    for expected in ("Removed 1 disposable path(s).", "Nothing to clean."):
        result = subprocess.run(
            [sys.executable, "-I", "-S", script],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=True,
        )
        assert result.stdout.strip() == expected
        assert not (tmp_path / "PRODUCTS.md").exists()


def test_clean_command_reports_a_failed_scan(capsys: pytest.CaptureFixture[str]) -> None:
    """Exit with the scan error on stderr and no cleanup success message.

    Args:
        capsys: Pytest fixture capturing both output streams.
    """
    with (
        patch("tools.clean.clean", side_effect=PermissionError("cannot scan src")),
        pytest.raises(SystemExit) as failure,
    ):
        main()

    assert failure.value.code == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == "error: cannot scan src\n"
