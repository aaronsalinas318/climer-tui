"""Terminal driver support for detecting when Space is released."""

from __future__ import annotations

import re

from textual import events
from textual._xterm_parser import XTermParser
from textual.drivers.linux_driver import KITTY_REPORT_EVENT_TYPES, LinuxDriver
from textual.keys import Keys

SPACE_RELEASE_KEY = "space_release"

_KITTY_PUSH_FLAGS = re.compile(r"\x1b\[>(\d+)u")
_KITTY_SEQUENCE = re.compile(r"\x1b\[([\d:;]+)([u~ABCDEFHPQRS])")


def enable_key_release_flag(data: str) -> str:
    """Add the Kitty report-event-types flag to a push-flags sequence."""
    match = _KITTY_PUSH_FLAGS.fullmatch(data)
    if match is None:
        return data
    flags = int(match.group(1)) | KITTY_REPORT_EVENT_TYPES
    return f"\x1b[>{flags}u"


class ClimerXTermParser(XTermParser):
    """XTerm parser that translates Kitty key-release events.

    Textual's bundled parser understands Kitty sequences but not the
    ``modifiers:event-type`` sub-field. CLImer requests event types so Space
    releases arrive as ``CSI 32;1:3u``. Those become a synthetic
    ``space_release`` key event; release events for other keys are ignored.
    """

    def _parse_extended_key(self, sequence: str) -> list[events.Key] | None:
        match = _KITTY_SEQUENCE.fullmatch(sequence)
        if match is None:
            return super()._parse_extended_key(sequence)

        codes, end = match.groups()
        fields = codes.split(";")
        if len(fields) < 2 or ":" not in fields[1]:
            return super()._parse_extended_key(sequence)

        modifiers, _, event_type_text = fields[1].partition(":")
        try:
            event_type = int(event_type_text or "1")
        except ValueError:
            return None

        normalized_fields = list(fields)
        normalized_fields[1] = modifiers or "1"
        normalized = f"\x1b[{';'.join(normalized_fields)}{end}"
        try:
            key_events = super()._parse_extended_key(normalized)
        except ValueError:
            return None
        if key_events is None:
            return None

        if event_type == 3:
            if any(key_event.key == "space" for key_event in key_events):
                return [events.Key(SPACE_RELEASE_KEY, None)]
            return [events.Key(Keys.Ignore, sequence)]
        return key_events


class ClimerLinuxDriver(LinuxDriver):
    """Linux driver that asks the terminal to report Space key releases."""

    def write(self, data: str) -> None:
        super().write(enable_key_release_flag(data))

    def run_input_thread(self) -> None:
        import textual.drivers.linux_driver as linux_driver_module

        original_parser = linux_driver_module.XTermParser
        linux_driver_module.XTermParser = ClimerXTermParser
        try:
            super().run_input_thread()
        finally:
            linux_driver_module.XTermParser = original_parser
