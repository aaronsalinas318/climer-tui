"""Tests for terminal key-release support in the Kitty keyboard protocol."""

from __future__ import annotations

from climer.terminal import (
    SPACE_RELEASE_KEY,
    ClimerLinuxDriver,
    ClimerXTermParser,
    enable_key_release_flag,
)


def _events(sequence: str) -> list[tuple[str, str | None]]:
    parser = ClimerXTermParser()
    return [
        (event.key, event.character)
        for event in parser.feed(sequence)
        if hasattr(event, "key")
    ]


def test_enable_key_release_flag_keeps_existing_flags() -> None:
    assert enable_key_release_flag("\x1b[>25u") == "\x1b[>27u"
    assert enable_key_release_flag("\x1b[?1049h") == "\x1b[?1049h"


def test_driver_writes_upgraded_kitty_flags(monkeypatch) -> None:
    written: list[str] = []
    monkeypatch.setattr(
        "textual.drivers.linux_driver.LinuxDriver.write",
        lambda _self, data: written.append(data),
    )
    driver = ClimerLinuxDriver.__new__(ClimerLinuxDriver)
    driver.write("\x1b[>25u")
    driver.write("\x1b[?1049h")
    assert written == ["\x1b[>27u", "\x1b[?1049h"]


def test_parser_handles_space_press_repeat_and_release() -> None:
    assert _events("\x1b[32u") == [("space", None)]
    assert _events("\x1b[32;1;32u") == [("space", " ")]
    assert _events("\x1b[32;1:1u") == [("space", None)]
    assert _events("\x1b[32;1:2u") == [("space", None)]
    assert _events("\x1b[32;1:3u") == [(SPACE_RELEASE_KEY, None)]
    assert _events("\x1b[32;1:3;32u") == [(SPACE_RELEASE_KEY, None)]


def test_parser_ignores_release_events_for_other_keys() -> None:
    assert _events("\x1b[97;1:3u") == []
    assert _events("a") == [("a", "a")]
