"""Check failure handling and the order of the documentation builds."""

import subprocess
from unittest.mock import patch

import pytest

from tools import check, docs


def test_check_stops_at_the_first_failure() -> None:
    with patch("tools.check.subprocess.run") as run:
        run.return_value = subprocess.CompletedProcess([], 3)
        with pytest.raises(SystemExit) as error:
            check.main()
    assert error.value.code == 3
    run.assert_called_once_with(("ruff", "check", "."), cwd=check.ROOT)


def test_preview_builds_the_site_root_before_the_japanese_edition() -> None:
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
    with patch("sys.argv", ["docs.py", "--serve"]), patch("tools.docs.subprocess.run") as run:
        run.side_effect = [subprocess.CompletedProcess([], code) for code in (0, 1)]
        with pytest.raises(SystemExit) as error:
            docs.main()
    assert error.value.code == 1
    assert run.call_count == 2
