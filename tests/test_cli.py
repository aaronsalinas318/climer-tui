"""Tests for the command-line entry point (`climer.cli`)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from climer import __version__, cli
from climer.cli import CliOptions, parse_args


def test_parse_args_defaults() -> None:
    assert parse_args([]) == CliOptions(
        session=1,
        inspection_seconds=15.0,
        db_path=None,
    )


def test_parse_args_custom_values() -> None:
    options = parse_args(
        [
            "--session",
            "3",
            "--inspection-seconds",
            "20.5",
            "--db-path",
            "/tmp/climer.db",
        ]
    )
    assert options == CliOptions(
        session=3,
        inspection_seconds=20.5,
        db_path=Path("/tmp/climer.db"),
    )


def test_parse_args_no_inspection_sets_zero() -> None:
    options = parse_args(["--no-inspection"])
    assert options.inspection_seconds == 0.0


def test_parse_args_allows_zero_inspection_seconds() -> None:
    options = parse_args(["--inspection-seconds", "0"])
    assert options.inspection_seconds == 0.0


def test_parse_args_rejects_conflicting_inspection_flags() -> None:
    with pytest.raises(SystemExit):
        parse_args(["--no-inspection", "--inspection-seconds", "10"])


@pytest.mark.parametrize("value", ["0", "-2", "abc"])
def test_parse_args_rejects_invalid_session(value: str) -> None:
    with pytest.raises(SystemExit):
        parse_args(["--session", value])


@pytest.mark.parametrize("value", ["-1", "nan", "inf", "abc"])
def test_parse_args_rejects_invalid_inspection_seconds(value: str) -> None:
    with pytest.raises(SystemExit):
        parse_args(["--inspection-seconds", value])


def test_version_flag_prints_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        parse_args(["--version"])
    assert exc_info.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_python_module_entry_point_runs_cli() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "climer", "--version"],
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert result.returncode == 0
    assert __version__ in result.stdout


def test_main_launches_app_with_options(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    class FakeApp:
        def __init__(self, **kwargs: object) -> None:
            captured.update(kwargs)

        def run(self) -> None:
            captured["ran"] = True

    monkeypatch.setattr(cli, "ClimerApp", FakeApp)

    cli.main(["--session", "2", "--no-inspection", "--db-path", "/tmp/test.db"])

    assert captured == {
        "db_path": Path("/tmp/test.db"),
        "initial_session": 2,
        "inspection_seconds": 0.0,
        "ran": True,
    }
