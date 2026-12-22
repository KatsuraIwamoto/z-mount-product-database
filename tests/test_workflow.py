"""Check failure handling and the order of the documentation builds."""

import os
import subprocess
import sys
from unittest.mock import ANY, patch

import pytest

from tools import check, docs


def test_check_stops_at_the_first_failure() -> None:
    """Stop after a failed lint check and propagate its exit status."""
    with patch("tools.check.subprocess.run") as run:
        run.return_value = subprocess.CompletedProcess([], 3)
        with pytest.raises(SystemExit) as error:
            check.main()
    assert error.value.code == 3
    run.assert_called_once_with(("ruff", "check", "."), cwd=check.ROOT, env=ANY)


def test_check_runs_the_full_suite_despite_local_pytest_options() -> None:
    """Run the full suite when PYTEST_ADDOPTS requests only the last failures."""
    with (
        patch.dict(os.environ, {"PYTEST_ADDOPTS": "--lf"}),
        patch("tools.check.subprocess.run") as run,
    ):
        run.return_value = subprocess.CompletedProcess([], 0)
        check.main()
        assert os.environ["PYTEST_ADDOPTS"] == "--lf"

    commands = [call.args[0] for call in run.call_args_list]
    pytest_command = (sys.executable, "-m", "pytest")
    assert commands.count(pytest_command) == 1
    assert ("zproduct-validate",) not in commands
    pytest_call = run.call_args_list[commands.index(pytest_command)]
    assert "PYTEST_ADDOPTS" not in pytest_call.kwargs["env"]


def test_preview_builds_the_site_root_before_the_japanese_edition() -> None:
    """Start the preview only after building the site root and then the Japanese edition."""
    with patch("sys.argv", ["docs.py", "--serve"]), patch("tools.docs.subprocess.run") as run:
        run.return_value = subprocess.CompletedProcess([], 0)
        with pytest.raises(SystemExit) as result:
            docs.main()
    assert result.value.code == 0
    english, japanese, server = [call.args[0] for call in run.call_args_list]
    assert english == [
        "zensical",
        "build",
        "--clean",
        "--strict",
        "--config-file",
        "zensical.en.toml",
    ]
    assert japanese == [
        "zensical",
        "build",
        "--clean",
        "--strict",
        "--config-file",
        "zensical.ja.toml",
    ]
    assert server[1:] == ["-m", "http.server", "8766", "--bind", "127.0.0.1", "--directory", "site"]


def test_preview_does_not_serve_a_partial_site() -> None:
    """Propagate a failed Japanese build without starting the preview server."""
    with patch("sys.argv", ["docs.py", "--serve"]), patch("tools.docs.subprocess.run") as run:
        run.side_effect = [subprocess.CompletedProcess([], code) for code in (0, 1)]
        with pytest.raises(SystemExit) as error:
            docs.main()
    assert error.value.code == 1
    assert run.call_count == 2
