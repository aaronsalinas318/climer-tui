"""Main Textual TUI application for CLImer."""

from __future__ import annotations

import math
import time
from enum import Enum
from pathlib import Path

from rich.align import Align
from rich.console import Console, RenderableType
from rich.text import Text
from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.timer import Timer
from textual.widgets import DataTable, Digits, Static, Tab, Tabs

from climer.ascii_cube import INITIAL_YAW, ROTATION_SPEED, render_ascii_cube
from climer.banner import (
    apply_rainbow_lines,
    rainbow_border_line,
    render_header_metadata,
    render_logo,
    render_shortcuts_bar,
)
from climer.cube_view import render_cube_text
from climer.db import Database, Session
from climer.modals import ConfirmModal, NewSessionModal
from climer.scramble import generate_scramble
from climer.scramble_view import render_scramble_art
from climer.stats import SessionStats, format_time


class TimerState(Enum):
    """Lifecycle states of the speedcubing timer."""

    IDLE = "idle"
    INSPECTION = "inspection"
    READY = "ready"
    RUNNING = "running"


def compute_size_tier(width: int, height: int) -> str:
    """Classify terminal dimensions into a responsive layout tier."""
    if width < 40 or height < 14:
        return "size-tiny"
    if width < 80 or height < 24:
        return "size-small"
    if width < 100 or height < 32:
        return "size-medium"
    return "size-large"


def format_clock(seconds: float) -> str:
    """Format stopwatch elapsed time as ``MM:SS.cc`` for the giant clock."""
    minutes, rem = divmod(max(0.0, seconds), 60.0)
    return f"{int(minutes):02d}:{rem:05.2f}"


class RainbowDigits(Digits):
    """Textual ``Digits`` widget with horizontal rainbow gradient or state color."""

    _CONSOLE = Console(width=200, color_system=None, highlight=False)

    def __init__(self, value: str = "00:00.00", **kwargs: object) -> None:
        super().__init__(value, **kwargs)
        self._accent_color: str | None = None

    def set_accent_color(self, color: str | None) -> None:
        """Set solid override color (None enables rainbow gradient)."""
        if self._accent_color != color:
            self._accent_color = color
            self.refresh()

    def render(self) -> RenderableType:
        base = super().render()
        with self._CONSOLE.capture() as capture:
            self._CONSOLE.print(base, end="")
        raw_lines = capture.get().splitlines()
        if not raw_lines:
            return base
        # Strip leading/trailing padding spaces added by Align before re-centering.
        stripped = [line.rstrip() for line in raw_lines]
        min_indent = min(
            (len(line) - len(line.lstrip()) for line in stripped if line.strip()),
            default=0,
        )
        trimmed = [line[min_indent:] for line in stripped]
        if self._accent_color is None:
            styled = apply_rainbow_lines(trimmed, start_hue=0.50, end_hue=0.86, bold=True)
        else:
            styled = Text("\n".join(trimmed), style=f"bold {self._accent_color}", no_wrap=True)
        return Align(styled, align="center")


class ClimerApp(App[None]):
    """CLImer: responsive pure-black terminal twisty puzzle timer."""

    TITLE = "CLImer"
    CSS_PATH = "app.tcss"

    BINDINGS = [
        Binding("space", "toggle_timer", "Iniciar/Parar", priority=False),
        Binding("space_release", "release_space", "Soltar", show=False),
        Binding("escape", "cancel_timer", "Cancelar", show=False),
        Binding("p", "toggle_plus_two", "+2"),
        Binding("d", "toggle_dnf", "DNF"),
        Binding("r", "remove_last", "Borrar"),
        Binding("c", "toggle_cube", "Cubo 2D"),
        Binding("n", "new_session", "Nueva sesión"),
        Binding("e", "delete_session", "Eliminar sesión"),
        Binding("q", "quit_app", "Salir"),
        Binding("1", "select_session(1)", "Sesión 1", show=False),
        Binding("2", "select_session(2)", "Sesión 2", show=False),
        Binding("3", "select_session(3)", "Sesión 3", show=False),
        Binding("4", "select_session(4)", "Sesión 4", show=False),
        Binding("5", "select_session(5)", "Sesión 5", show=False),
        Binding("6", "select_session(6)", "Sesión 6", show=False),
        Binding("7", "select_session(7)", "Sesión 7", show=False),
        Binding("8", "select_session(8)", "Sesión 8", show=False),
        Binding("9", "select_session(9)", "Sesión 9", show=False),
    ]

    _SIZE_CLASSES = ("size-large", "size-medium", "size-small", "size-tiny")
    _STATE_CLASSES = ("-inspection", "-ready", "-warning", "-plus-two", "-dnf", "-running")
    # Some terminals (notably foot + Hyprland) synthesize key auto-repeat as
    # a release immediately followed by a press. A real release is confirmed
    # once no press follows within this grace period; the confirmed release
    # timestamp is backdated so starting the stopwatch loses no precision.
    _SPACE_RELEASE_GRACE = 0.08
    _STATE_COLORS: dict[str | None, str | None] = {
        None: None,
        "-running": None,
        "-inspection": "#3fb950",
        "-ready": "#3fb950",
        "-warning": "#d29922",
        "-plus-two": "#ffaf00",
        "-dnf": "#ff5555",
    }
    _IDLE_STATUS = "IDLE / INSPECTION 15s • [Space] Iniciar/Parar • [Esc] Cancelar"
    _HERO_CUBE_FRAME_INTERVAL = 0.09

    def __init__(
        self,
        *,
        db_path: str | Path | None = None,
        initial_session: int = 1,
        inspection_seconds: float = 15.0,
        penalty_seconds: float = 2.0,
        scramble_length: int = 20,
    ) -> None:
        super().__init__()
        self.db = Database(db_path)
        self.inspection_seconds = max(0.0, float(inspection_seconds))
        self.penalty_seconds = max(0.0, float(penalty_seconds))
        self.scramble_length = scramble_length

        self.db.ensure_default_session("3x3")
        if self.db.get_session(initial_session) is not None:
            self.current_session = initial_session
        else:
            self.current_session = self.db.get_sessions()[0].number

        self.timer_state = TimerState.IDLE
        self._state_started_at = 0.0
        self._inspection_plus_two = False
        self._space_held = False
        self._release_timer: Timer | None = None
        self._pending_release_at: float | None = None
        self._ready_starts_inspection = False
        self._last_display_text = "00:00.00"
        self._tick_timer: Timer | None = None
        self._hero_cube_yaw = INITIAL_YAW
        self._hero_cube_timer: Timer | None = None
        self.current_scramble = generate_scramble(self.scramble_length)
        self._size_tier = "size-large"
        self._cube_visible_override: bool | None = None

    def get_driver_class(self):
        """Use a Linux driver that enables terminal key-release reporting."""
        try:
            from climer.terminal import ClimerLinuxDriver
        except ImportError:
            return super().get_driver_class()
        return ClimerLinuxDriver

    def _idle_status_text(self) -> str:
        if self.inspection_seconds > 0:
            insp = int(self.inspection_seconds)
            return f"IDLE / INSPECTION {insp}s • [Space] Iniciar/Parar • [Esc] Cancelar"
        return "IDLE • [Space] Iniciar/Parar • [Esc] Cancelar"

    def compose(self) -> ComposeResult:
        with Horizontal(id="hero-header"):
            yield Static(render_ascii_cube(self._hero_cube_yaw), id="hero-cube")
            with Vertical(id="hero-title-block"):
                yield Static(render_logo(), id="hero-logo")
                yield Static("", id="hero-meta")

        with Vertical(id="scramble-box"):
            yield Static("", id="scramble-rule-top")
            with Horizontal(id="scramble-body"):
                with Vertical(id="scramble-text-col"):
                    yield Static("SCRAMBLE:", id="scramble-label")
                    yield Static(self.current_scramble, id="scramble-panel")
                with Vertical(id="cube-panel"):
                    yield Static("", id="cube-preview")
            yield Static("", id="scramble-rule-bottom")

        with Vertical(id="timer-area"):
            yield RainbowDigits("00:00.00", id="timer-digits")
            yield Static("00:00.00", id="timer-compact")
            yield Static(Text(self._idle_status_text()), id="timer-status")

        with Vertical(id="session-bar"):
            yield Tabs(id="session-tabs")
            yield Static("", id="session-compact-label")

        yield Static(render_shortcuts_bar(), id="shortcuts-bar")
        yield Static("", id="stats-strip")

        with Horizontal(id="workspace"):
            with Vertical(id="stats-panel-box"):
                yield Static("", id="stats-panel")
            with Vertical(id="history-panel"):
                yield DataTable(id="history-table", cursor_type="row")

        yield Static("Agranda la terminal", id="tiny-hint")
        with Horizontal(id="app-footer"):
            yield Static("", id="footer-left")
            yield Static("size-large", id="footer-right")

    async def on_mount(self) -> None:
        self.query_one("#stats-panel-box").border_title = "SESSION STATS"
        self.query_one("#history-panel").border_title = "RECENT SOLVES"

        table = self.query_one("#history-table", DataTable)
        table.add_columns("#", "Time", "Ao5", "Ao12")

        self._tick_timer = self.set_interval(1 / 60, self._on_tick, pause=True)
        self._hero_cube_timer = self.set_interval(
            self._HERO_CUBE_FRAME_INTERVAL,
            self._on_hero_cube_tick,
            pause=True,
        )
        self._apply_size_tier(self.size.width, self.size.height)
        await self._refresh_sessions()
        self._refresh_solves_and_stats()
        self._refresh_cube_preview()
        self._refresh_scramble_borders()
        self._refresh_scramble_display()
        self._set_timer_display(
            "00:00.00",
            state_class=None,
            status=self._idle_status_text(),
        )

    def on_unmount(self) -> None:
        self._cancel_pending_release()
        if self._tick_timer is not None:
            self._tick_timer.stop()
        if self._hero_cube_timer is not None:
            self._hero_cube_timer.stop()
        self.db.close()

    # ------------------------------------------------------------------
    # Responsive layout (never crash or exit on small terminals)
    # ------------------------------------------------------------------

    def on_resize(self, event: events.Resize) -> None:
        self._apply_size_tier(event.size.width, event.size.height)
        if self.is_mounted:
            self._refresh_scramble_borders()
            self._refresh_scramble_display(event.size.width)

    def _apply_size_tier(self, width: int, height: int) -> None:
        new_tier = compute_size_tier(width, height)
        tier_changed = new_tier != self._size_tier
        self._size_tier = new_tier
        for cls in self._SIZE_CLASSES:
            self.screen.set_class(cls == new_tier, cls)
        if self.is_mounted:
            self.query_one("#footer-right", Static).update(new_tier)
        self._sync_cube_visibility()
        self._sync_hero_cube_animation()
        if tier_changed and self.is_mounted:
            self._refresh_cube_preview()

    def _sync_cube_visibility(self) -> None:
        if not self.is_mounted:
            return
        cube_panel = self.query_one("#cube-panel")
        if self._cube_visible_override is not None:
            visible = self._cube_visible_override
        else:
            visible = self._size_tier in ("size-large", "size-medium")
        cube_panel.set_class(not visible, "-hidden")

    def _sync_hero_cube_animation(self) -> None:
        if self._hero_cube_timer is None:
            return
        if self._size_tier == "size-large":
            self._hero_cube_timer.resume()
        else:
            self._hero_cube_timer.pause()

    def _on_hero_cube_tick(self) -> None:
        if not self.is_mounted or self._size_tier != "size-large":
            return
        step = ROTATION_SPEED * self._HERO_CUBE_FRAME_INTERVAL
        self._hero_cube_yaw = (self._hero_cube_yaw + step) % math.tau
        self.query_one("#hero-cube", Static).update(render_ascii_cube(self._hero_cube_yaw))

    def _refresh_scramble_borders(self) -> None:
        if not self.is_mounted:
            return
        width = max(self.size.width - 2, 4)
        self.query_one("#scramble-rule-top", Static).update(rainbow_border_line(width, top=True))
        self.query_one("#scramble-rule-bottom", Static).update(
            rainbow_border_line(width, top=False)
        )

    # ------------------------------------------------------------------
    # Rendering helpers
    # ------------------------------------------------------------------

    def _set_timer_display(
        self,
        text: str,
        *,
        state_class: str | None,
        status: str,
    ) -> None:
        self._last_display_text = text
        timer_area = self.query_one("#timer-area")
        for cls in self._STATE_CLASSES:
            timer_area.set_class(cls == state_class, cls)
        digits = self.query_one("#timer-digits", RainbowDigits)
        digits.set_accent_color(self._STATE_COLORS.get(state_class))
        digits.update(text)
        self.query_one("#timer-compact", Static).update(Text(text))
        self.query_one("#timer-status", Static).update(Text(status))

    def _format_stats_panel(self, stats: SessionStats) -> str:
        valid = stats.count - stats.dnf_count
        return "\n".join(
            [
                f"Solves: {valid}/{stats.count}",
                f"DNF:    {stats.dnf_count}",
                f"Best:   {format_time(stats.best)}",
                f"Worst:  {format_time(stats.worst)}",
                f"Mean:   {format_time(stats.mean)}",
                f"Ao5:    {format_time(stats.current_ao5)}  (best: {format_time(stats.best_ao5)})",
                (
                    f"Ao12:   {format_time(stats.current_ao12)}"
                    f"  (best: {format_time(stats.best_ao12)})"
                ),
            ]
        )

    def _format_stats_strip(self, stats: SessionStats) -> str:
        return (
            f"n:{stats.count}  "
            f"best:{format_time(stats.best)}  "
            f"ao5:{format_time(stats.current_ao5)}  "
            f"ao12:{format_time(stats.current_ao12)}  "
            f"avg:{format_time(stats.mean)}"
        )

    def _refresh_header_meta(self, stats: SessionStats) -> None:
        valid = stats.count - stats.dnf_count
        self.query_one("#hero-meta", Static).update(
            render_header_metadata(
                valid_solves=valid,
                total_solves=stats.count,
            )
        )
        self.query_one("#footer-left", Static).update(
            f"CLImer • {stats.count} solves"
        )

    async def _refresh_sessions(self) -> None:
        sessions: list[Session] = self.db.get_sessions()
        tabs = self.query_one("#session-tabs", Tabs)
        await tabs.clear()
        active_id = f"session-{self.current_session}"
        current_label = ""
        for session in sessions:
            tab_id = f"session-{session.number}"
            label = f"{session.number}. {session.name}"
            await tabs.add_tab(Tab(label, id=tab_id))
            if session.number == self.current_session:
                current_label = label
        if sessions:
            tabs.active = active_id
        self.query_one("#session-compact-label", Static).update(
            f"Sesión {current_label}" if current_label else "Sin sesión"
        )

    def _refresh_solves_and_stats(self) -> None:
        table = self.query_one("#history-table", DataTable)
        table.clear()
        solves = self.db.get_solves(self.current_session, limit=100)
        for solve in solves:
            if solve.dnf:
                time_cell = Text("DNF", style="bold #ff5555")
            elif solve.plus_two:
                time_cell = Text(
                    format_time(solve.effective_time, plus_two=True),
                    style="bold #ffaf00",
                )
            else:
                time_cell = Text(format_time(solve.effective_time), style="#e6edf3")
            table.add_row(
                Text(str(solve.number), style="#8b949e"),
                time_cell,
                Text(format_time(solve.ao5), style="#e6edf3"),
                Text(format_time(solve.ao12), style="#e6edf3"),
            )

        stats = self.db.get_session_stats(self.current_session)
        self.query_one("#stats-panel", Static).update(self._format_stats_panel(stats))
        self.query_one("#stats-strip", Static).update(self._format_stats_strip(stats))
        self._refresh_header_meta(stats)

    def _refresh_cube_preview(self) -> None:
        if not self.is_mounted:
            return
        compact = self._size_tier != "size-large"
        preview = render_cube_text(self.current_scramble, compact=compact)
        self.query_one("#cube-preview", Static).update(preview)

    def _refresh_scramble_display(self, screen_width: int | None = None) -> None:
        if not self.is_mounted:
            return
        panel = self.query_one("#scramble-panel", Static)
        box = self.query_one("#scramble-box")
        art = None
        if self._size_tier == "size-large":
            current_width = self.size.width if screen_width is None else screen_width
            art = render_scramble_art(self.current_scramble, max(current_width - 50, 8))
        if art is not None:
            panel.update(art)
            line_count = len(art.plain.splitlines())
            box.set_class(line_count >= 9, "-scramble-no-label")
        else:
            panel.update(self.current_scramble)
            box.set_class(False, "-scramble-no-label")

    def _next_scramble(self) -> None:
        self.current_scramble = generate_scramble(self.scramble_length)
        self._refresh_scramble_display()
        self._refresh_cube_preview()

    # ------------------------------------------------------------------
    # Timer lifecycle (no busy-wait)
    # ------------------------------------------------------------------

    def _start_inspection(self, started_at: float | None = None) -> None:
        self.timer_state = TimerState.INSPECTION
        self._state_started_at = time.perf_counter() if started_at is None else started_at
        self._inspection_plus_two = False
        if self._tick_timer is not None:
            self._tick_timer.resume()
        self._set_timer_display(
            f"{self.inspection_seconds:.1f}",
            state_class="-inspection",
            status="INSPECTION • [Space] Iniciar • [Esc] Cancelar",
        )

    def _start_running(self, started_at: float | None = None) -> None:
        self.timer_state = TimerState.RUNNING
        self._state_started_at = time.perf_counter() if started_at is None else started_at
        if self._tick_timer is not None:
            self._tick_timer.resume()
        self._set_timer_display(
            "00:00.00",
            state_class="-running",
            status="RUNNING • [Space] Detener • [Esc] Cancelar",
        )

    def _enter_ready(self, *, start_inspection: bool) -> None:
        """Freeze the timer in green while Space is held, without timing."""
        self.timer_state = TimerState.READY
        self._ready_starts_inspection = start_inspection
        self._stop_tick()
        display = f"{self.inspection_seconds:.1f}" if start_inspection else "00:00.00"
        status = (
            "READY • Suelta [Space] para iniciar inspección"
            if start_inspection
            else "READY • Suelta [Space] para iniciar"
        )
        self._set_timer_display(
            display,
            state_class="-ready",
            status=status,
        )

    def _stop_tick(self) -> None:
        if self._tick_timer is not None:
            self._tick_timer.pause()

    def _on_tick(self) -> None:
        if self.timer_state is TimerState.READY:
            return
        elapsed = time.perf_counter() - self._state_started_at
        if self.timer_state is TimerState.INSPECTION:
            remaining = self.inspection_seconds - elapsed
            if remaining > 0:
                cls = "-warning" if remaining <= 3.0 else "-inspection"
                text = f"{remaining:.1f}"
                if text != self._last_display_text:
                    self._set_timer_display(
                        text,
                        state_class=cls,
                        status="INSPECTION • [Space] Iniciar • [Esc] Cancelar",
                    )
            elif elapsed < self.inspection_seconds + self.penalty_seconds:
                self._inspection_plus_two = True
                if self._last_display_text != "+2":
                    self._set_timer_display(
                        "+2",
                        state_class="-plus-two",
                        status="PENALTY +2 • ¡Inicia ya!",
                    )
            else:
                self._stop_tick()
                self.timer_state = TimerState.IDLE
                self._inspection_plus_two = False
                self.db.add_solve(
                    self.current_session,
                    None,
                    scramble=self.current_scramble,
                    dnf=True,
                )
                self._set_timer_display(
                    "DNF",
                    state_class="-dnf",
                    status="Inspección agotada (DNF) • [Space] Continuar",
                )
                self._next_scramble()
                self._refresh_solves_and_stats()
        elif self.timer_state is TimerState.RUNNING:
            text = format_clock(elapsed)
            if text != self._last_display_text:
                self._set_timer_display(
                    text,
                    state_class="-running",
                    status="RUNNING • [Space] Detener • [Esc] Cancelar",
                )

    def _timer_is_busy(self) -> bool:
        return self.timer_state is not TimerState.IDLE

    # ------------------------------------------------------------------
    # Actions & events
    # ------------------------------------------------------------------

    def on_tabs_tab_activated(self, event: Tabs.TabActivated) -> None:
        if self._timer_is_busy() or not event.tab or not event.tab.id:
            return
        if not event.tab.id.startswith("session-"):
            return
        number = int(event.tab.id.removeprefix("session-"))
        if number == self.current_session:
            return
        session = self.db.get_session(number)
        if session is not None:
            self.current_session = number
            self.query_one("#session-compact-label", Static).update(
                f"Sesión {session.number}. {session.name}"
            )
            self._refresh_solves_and_stats()

    def action_toggle_timer(self) -> None:
        if isinstance(self.screen, (NewSessionModal, ConfirmModal)):
            return
        if self._space_held:
            # A press right after a release is the second half of a synthetic
            # auto-repeat pair: keep holding instead of releasing/restarting.
            self._cancel_pending_release()
            return
        self._space_held = True
        if self.timer_state is TimerState.IDLE:
            self._inspection_plus_two = False
            self._enter_ready(start_inspection=self.inspection_seconds > 0)
        elif self.timer_state is TimerState.INSPECTION:
            self._enter_ready(start_inspection=False)
        elif self.timer_state is TimerState.READY:
            return
        elif self.timer_state is TimerState.RUNNING:
            elapsed = round(time.perf_counter() - self._state_started_at, 2)
            self._stop_tick()
            self.timer_state = TimerState.IDLE
            plus_two = self._inspection_plus_two
            self._inspection_plus_two = False
            solve = self.db.add_solve(
                self.current_session,
                elapsed,
                scramble=self.current_scramble,
                plus_two=plus_two,
            )
            clock_text = format_clock(solve.effective_time or 0.0)
            if solve.plus_two:
                clock_text = f"{clock_text}+"
            self._set_timer_display(
                clock_text,
                state_class="-plus-two" if solve.plus_two else None,
                status="Guardado • [Space] Siguiente tiempo",
            )
            self._next_scramble()
            self._refresh_solves_and_stats()

    def action_release_space(self) -> None:
        if not self._space_held or self._release_timer is not None:
            return
        if isinstance(self.screen, (NewSessionModal, ConfirmModal)):
            self._space_held = False
            return
        self._pending_release_at = time.perf_counter()
        self._release_timer = self.set_timer(
            self._SPACE_RELEASE_GRACE,
            self._finalize_space_release,
        )

    def _cancel_pending_release(self) -> None:
        if self._release_timer is not None:
            self._release_timer.stop()
            self._release_timer = None
        self._pending_release_at = None

    def _finalize_space_release(self) -> None:
        released_at = self._pending_release_at or time.perf_counter()
        self._release_timer = None
        self._pending_release_at = None
        if not self._space_held:
            return
        self._space_held = False
        if isinstance(self.screen, (NewSessionModal, ConfirmModal)):
            return
        if self.timer_state is TimerState.READY:
            if self._ready_starts_inspection:
                self._ready_starts_inspection = False
                self._start_inspection(started_at=released_at)
            else:
                self._start_running(started_at=released_at)

    def action_cancel_timer(self) -> None:
        if not self._timer_is_busy():
            return
        self._stop_tick()
        self.timer_state = TimerState.IDLE
        self._inspection_plus_two = False
        self._set_timer_display(
            "00:00.00",
            state_class=None,
            status=f"Cancelado • {self._idle_status_text()}",
        )

    def action_toggle_plus_two(self) -> None:
        if self._timer_is_busy():
            return
        updated = self.db.toggle_plus_two(self.current_session)
        if updated is None:
            return
        self._refresh_solves_and_stats()
        if updated.dnf:
            self._set_timer_display("DNF", state_class="-dnf", status="Último tiempo: DNF (+2)")
        else:
            clock_text = format_clock(updated.effective_time or 0.0)
            if updated.plus_two:
                clock_text = f"{clock_text}+"
            self._set_timer_display(
                clock_text,
                state_class="-plus-two" if updated.plus_two else None,
                status="+2 aplicado" if updated.plus_two else "+2 quitado",
            )

    def action_toggle_dnf(self) -> None:
        if self._timer_is_busy():
            return
        updated = self.db.toggle_dnf(self.current_session)
        if updated is None:
            return
        self._refresh_solves_and_stats()
        if updated.dnf:
            self._set_timer_display("DNF", state_class="-dnf", status="Marcado como DNF")
        else:
            clock_text = format_clock(updated.effective_time or 0.0)
            if updated.plus_two:
                clock_text = f"{clock_text}+"
            self._set_timer_display(
                clock_text,
                state_class="-plus-two" if updated.plus_two else None,
                status="DNF quitado",
            )

    def action_remove_last(self) -> None:
        if self._timer_is_busy():
            return
        if self.db.remove_last_solve(self.current_session):
            self._refresh_solves_and_stats()
            self._set_timer_display(
                "00:00.00",
                state_class=None,
                status=f"Último tiempo eliminado • {self._idle_status_text()}",
            )

    def action_toggle_cube(self) -> None:
        cube_panel = self.query_one("#cube-panel")
        currently_hidden = cube_panel.has_class("-hidden")
        self._cube_visible_override = currently_hidden
        self._sync_cube_visibility()

    async def action_select_session(self, number: int) -> None:
        if self._timer_is_busy():
            return
        if self.db.get_session(number) is not None:
            self.current_session = number
            await self._refresh_sessions()
            self._refresh_solves_and_stats()
        else:
            self._open_new_session_modal(number)

    def action_new_session(self) -> None:
        if self._timer_is_busy():
            return
        self._open_new_session_modal(self.db.next_session_number())

    def _open_new_session_modal(self, session_number: int) -> None:
        def handle_result(name: str | None) -> None:
            if name is None:
                return
            self.db.add_session(session_number, name)
            self.current_session = session_number
            self.run_worker(self._refresh_sessions(), exclusive=True)
            self._refresh_solves_and_stats()

        self.push_screen(NewSessionModal(session_number), handle_result)

    def action_delete_session(self) -> None:
        if self._timer_is_busy():
            return
        session = self.db.get_session(self.current_session)
        if session is None:
            return

        def handle_confirm(confirmed: bool | None) -> None:
            if not confirmed:
                return
            self.db.delete_session(session.number)
            remaining = self.db.get_sessions()
            if not remaining:
                self.db.ensure_default_session("3x3")
                remaining = self.db.get_sessions()
            self.current_session = remaining[0].number
            self.run_worker(self._refresh_sessions(), exclusive=True)
            self._refresh_solves_and_stats()
            self._set_timer_display(
                "00:00.00",
                state_class=None,
                status=f"Sesión '{session.name}' eliminada",
            )

        self.push_screen(
            ConfirmModal(
                title="Eliminar sesión",
                message=f"¿Eliminar '{session.name}' (#{session.number}) y todos sus tiempos?",
            ),
            handle_confirm,
        )

    def action_quit_app(self) -> None:
        self.exit()
