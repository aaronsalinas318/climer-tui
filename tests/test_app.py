"""Async UI tests for ClimerApp using Textual's Pilot."""

from __future__ import annotations

from pathlib import Path

import pytest
from textual.widgets import DataTable, Input, Static

from climer.app import (
    ClimerApp,
    RainbowDigits,
    TimerState,
    compute_size_tier,
    format_clock,
)
from climer.ascii_cube import render_ascii_cube
from climer.banner import (
    rainbow_border_line,
    render_header_metadata,
    render_logo,
)
from climer.modals import ConfirmModal, NewSessionModal


def test_format_clock_and_banner_helpers() -> None:
    assert format_clock(0.0) == "00:00.00"
    assert format_clock(14.38) == "00:14.38"
    assert format_clock(65.09) == "01:05.09"
    assert render_ascii_cube().plain
    logo_lines = render_logo().plain.splitlines()
    assert len(logo_lines) == 5
    assert all(len(line) == 35 for line in logo_lines)
    assert logo_lines[0].endswith("█████")
    assert logo_lines[2].endswith("█████")
    assert rainbow_border_line(40, top=True).plain.startswith("╭")
    assert rainbow_border_line(40, top=False).plain.endswith("╯")
    meta = render_header_metadata(valid_solves=4, total_solves=5)
    assert "3×3×3" in meta.plain
    assert "Solves 4/5" in meta.plain
    assert "Session" not in meta.plain
    assert "Textual" not in meta.plain
    assert "0.2.0" not in meta.plain


def test_compute_size_tier() -> None:
    assert compute_size_tier(120, 40) == "size-large"
    assert compute_size_tier(100, 32) == "size-large"
    assert compute_size_tier(90, 28) == "size-medium"
    assert compute_size_tier(80, 24) == "size-medium"
    assert compute_size_tier(60, 20) == "size-small"
    assert compute_size_tier(40, 14) == "size-small"
    assert compute_size_tier(39, 20) == "size-tiny"
    assert compute_size_tier(80, 10) == "size-tiny"
    assert compute_size_tier(20, 6) == "size-tiny"


@pytest.mark.parametrize(
    ("width", "height", "expected_class"),
    [
        (120, 40, "size-large"),
        (80, 24, "size-medium"),
        (50, 16, "size-small"),
        (20, 6, "size-tiny"),
    ],
)
async def test_app_never_closes_across_window_sizes(
    tmp_path: Path,
    width: int,
    height: int,
    expected_class: str,
) -> None:
    db_file = tmp_path / "test.db"
    app = ClimerApp(db_path=db_file, inspection_seconds=0)
    async with app.run_test(size=(width, height)) as pilot:
        await pilot.pause()
        assert app.is_running
        assert app.screen.has_class(expected_class)
        assert str(app.query_one("#footer-right", Static).render()) == expected_class
        # Shrinking dynamically to extreme size must preserve timer & scramble.
        scramble = app.current_scramble
        await pilot.resize_terminal(20, 6)
        await pilot.pause()
        assert app.is_running
        assert app.screen.has_class("size-tiny")
        assert str(app.query_one("#footer-right", Static).render()) == "size-tiny"
        assert app.current_scramble == scramble


async def test_timer_flow_and_penalties(tmp_path: Path) -> None:
    db_file = tmp_path / "test.db"
    app = ClimerApp(db_path=db_file, inspection_seconds=0)
    async with app.run_test(size=(120, 40)) as pilot:
        assert app.timer_state is TimerState.IDLE
        initial_scramble = app.current_scramble

        # Pressing space turns green (ready) without starting; release starts.
        await pilot.press("space")
        assert app.timer_state is TimerState.READY
        assert app.query_one("#timer-area").has_class("-ready")
        assert app.query_one("#timer-digits", RainbowDigits)._accent_color == "#3fb950"
        await pilot.press("space")  # key repeat while held is ignored
        assert app.timer_state is TimerState.READY
        await pilot.pause(0.05)
        assert app.timer_state is TimerState.READY
        await pilot.press("space_release")
        await pilot.pause(0.12)
        assert app.timer_state is TimerState.RUNNING
        await pilot.pause(0.05)

        # Stopping still happens on press; releasing afterwards must not restart.
        await pilot.press("space")
        assert app.timer_state is TimerState.IDLE
        await pilot.press("space_release")
        await pilot.pause(0.12)
        assert app.timer_state is TimerState.IDLE
        assert app.current_scramble != initial_scramble

        solves = app.db.get_solves(1)
        assert len(solves) == 1
        table = app.query_one("#history-table", DataTable)
        assert table.row_count == 1

        # Toggle +2.
        await pilot.press("p")
        assert app.db.get_solves(1)[0].plus_two is True

        # Toggle DNF on and off.
        await pilot.press("d")
        assert app.db.get_solves(1)[0].dnf is True
        await pilot.press("d")
        assert app.db.get_solves(1)[0].dnf is False

        # Remove last solve.
        await pilot.press("r")
        assert app.db.get_solves(1) == []
        assert table.row_count == 0


async def test_inspection_and_escape_cancel(tmp_path: Path) -> None:
    db_file = tmp_path / "test.db"
    app = ClimerApp(db_path=db_file, inspection_seconds=15)
    async with app.run_test(size=(100, 32)) as pilot:
        # Holding Space freezes the inspection clock at 15 in green and
        # records nothing, even while key-repeat events arrive.
        await pilot.press("space")
        assert app.timer_state is TimerState.READY
        assert app._last_display_text == "15.0"
        assert app.query_one("#timer-area").has_class("-ready")
        await pilot.press("space")
        assert app.timer_state is TimerState.READY

        # foot + Hyprland synthesize auto-repeat as release+press pairs.
        # Those must not start the countdown, the stopwatch, or record solves.
        for _ in range(5):
            app.action_release_space()
            app.action_toggle_timer()
        await pilot.pause(0.1)
        assert app.timer_state is TimerState.READY
        assert app._last_display_text == "15.0"
        assert app._space_held is True
        assert app.db.get_solves(1) == []

        # A real release starts the 15 -> 0 inspection countdown, not the stopwatch.
        await pilot.press("space_release")
        await pilot.pause(0.12)
        assert app.timer_state is TimerState.INSPECTION
        await pilot.pause(0.2)
        assert app._last_display_text != "15.0"
        assert app.db.get_solves(1) == []

        # Holding during inspection and releasing starts the stopwatch.
        await pilot.press("space")
        assert app.timer_state is TimerState.READY
        assert app.query_one("#timer-area").has_class("-ready")
        await pilot.press("space_release")
        await pilot.pause(0.12)
        assert app.timer_state is TimerState.RUNNING

        # Escape cancels the stopwatch without recording a solve.
        await pilot.press("escape")
        assert app.timer_state is TimerState.IDLE
        assert app.db.get_solves(1) == []


async def test_hero_ascii_cube_animates_only_when_large(tmp_path: Path) -> None:
    db_file = tmp_path / "test.db"
    app = ClimerApp(db_path=db_file, inspection_seconds=0)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        assert app.screen.has_class("size-medium")
        hero_cube = app.query_one("#hero-cube", Static)
        initial_plain = hero_cube.render().plain
        assert any(0x2801 <= ord(char) <= 0x28FF for char in initial_plain)
        frozen_yaw = app._hero_cube_yaw
        await pilot.pause(0.25)
        assert app._hero_cube_yaw == frozen_yaw
        assert hero_cube.render().plain == initial_plain

        await pilot.resize_terminal(120, 40)
        await pilot.pause(0.25)
        assert app.screen.has_class("size-large")
        assert app._hero_cube_yaw != frozen_yaw
        assert hero_cube.render().plain != initial_plain

        await pilot.resize_terminal(50, 16)
        await pilot.pause()
        paused_yaw = app._hero_cube_yaw
        await pilot.pause(0.25)
        assert app._hero_cube_yaw == paused_yaw


async def test_large_scramble_art_and_responsive_fallback(tmp_path: Path) -> None:
    db_file = tmp_path / "test.db"
    app = ClimerApp(db_path=db_file, inspection_seconds=0)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        assert app.query_one("#hero-cube").region.y >= 1
        panel = app.query_one("#scramble-panel", Static)
        rendered = panel.render().plain
        lines = rendered.splitlines()
        assert len(lines) == 6
        assert any(char in {"█", "▀", "▄"} for char in rendered)
        assert max(len(line) for line in lines) <= panel.region.width

        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        assert panel.render().plain == app.current_scramble

        await pilot.resize_terminal(120, 40)
        await pilot.pause()
        assert any(char in {"█", "▀", "▄"} for char in panel.render().plain)


async def test_toggle_cube_preview(tmp_path: Path) -> None:
    db_file = tmp_path / "test.db"
    app = ClimerApp(db_path=db_file, inspection_seconds=0)
    async with app.run_test(size=(120, 40)) as pilot:
        cube_panel = app.query_one("#cube-panel")
        cube_preview = app.query_one("#cube-preview", Static)
        assert not cube_panel.has_class("-hidden")
        assert cube_preview.render()

        await pilot.press("c")
        assert cube_panel.has_class("-hidden")
        await pilot.press("c")
        assert not cube_panel.has_class("-hidden")


async def test_create_and_delete_session_modals(tmp_path: Path) -> None:
    db_file = tmp_path / "test.db"
    app = ClimerApp(db_path=db_file, inspection_seconds=0)
    async with app.run_test(size=(120, 40)) as pilot:
        # Open new session modal with 'n'.
        await pilot.press("n")
        await pilot.pause()
        assert isinstance(app.screen, NewSessionModal)

        inp = app.screen.query_one("#session-name-input", Input)
        inp.value = "OH"
        await pilot.press("enter")
        await pilot.pause()

        assert len(app.db.get_sessions()) == 2
        assert app.current_session == 2

        # Delete current session via confirmation modal.
        await pilot.press("e")
        await pilot.pause()
        assert isinstance(app.screen, ConfirmModal)
        await pilot.press("y")
        await pilot.pause()

        sessions = app.db.get_sessions()
        assert [s.number for s in sessions] == [1]
        assert app.current_session == 1
