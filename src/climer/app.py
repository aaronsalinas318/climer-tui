"""Main Textual TUI application for CLImer."""

from __future__ import annotations

import time
from enum import Enum
from pathlib import Path

from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.timer import Timer
from textual.widgets import DataTable, Digits, Footer, Static, Tab, Tabs

from climer.cube_view import render_cube_text
from climer.db import Database, Session
from climer.modals import ConfirmModal, NewSessionModal
from climer.scramble import generate_scramble
from climer.stats import SessionStats, format_time


class TimerState(Enum):
    """Lifecycle states of the speedcubing timer."""

    IDLE = "idle"
    INSPECTION = "inspection"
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


class ClimerApp(App[None]):
    """CLImer: responsive terminal twisty puzzle timer."""

    TITLE = "CLImer"
    CSS_PATH = "app.tcss"

    BINDINGS = [
        Binding("space", "toggle_timer", "Iniciar/Parar", priority=False),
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
    _STATE_CLASSES = ("-inspection", "-warning", "-plus-two", "-dnf", "-running")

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
        self._last_display_text = "0.00"
        self._tick_timer: Timer | None = None
        self.current_scramble = generate_scramble(self.scramble_length)
        self._size_tier = "size-large"
        self._cube_visible_override: bool | None = None

    def compose(self) -> ComposeResult:
        with Vertical(id="session-bar"):
            yield Tabs(id="session-tabs")
            yield Static("", id="session-compact-label")
        yield Static(self.current_scramble, id="scramble-panel")
        with Vertical(id="timer-area"):
            yield Digits("0.00", id="timer-digits")
            yield Static("0.00", id="timer-compact")
            yield Static("Espacio para iniciar", id="timer-status")
        yield Static("", id="stats-strip")
        with Horizontal(id="workspace"):
            with Vertical(id="history-panel"):
                yield Static("Historial", id="history-title")
                yield DataTable(id="history-table", cursor_type="row")
            with Vertical(id="side-panel"):
                yield Static("", id="stats-panel")
                with Vertical(id="cube-panel"):
                    yield Static("", id="cube-preview")
        yield Static("Agranda la terminal", id="tiny-hint")
        yield Footer()

    async def on_mount(self) -> None:
        table = self.query_one("#history-table", DataTable)
        table.add_columns("#", "Tiempo", "ao5", "ao12")
        self._tick_timer = self.set_interval(1 / 60, self._on_tick, pause=True)
        self._apply_size_tier(self.size.width, self.size.height)
        await self._refresh_sessions()
        self._refresh_solves_and_stats()
        self._refresh_cube_preview()
        self._set_timer_display("0.00", state_class=None, status="Espacio para iniciar")

    def on_unmount(self) -> None:
        if self._tick_timer is not None:
            self._tick_timer.stop()
        self.db.close()

    # ------------------------------------------------------------------
    # Responsive layout (never crash or exit on small terminals)
    # ------------------------------------------------------------------

    def on_resize(self, event: events.Resize) -> None:
        self._apply_size_tier(event.size.width, event.size.height)

    def _apply_size_tier(self, width: int, height: int) -> None:
        new_tier = compute_size_tier(width, height)
        tier_changed = new_tier != self._size_tier
        self._size_tier = new_tier
        for cls in self._SIZE_CLASSES:
            self.screen.set_class(cls == new_tier, cls)
        self._sync_cube_visibility()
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
        self.query_one("#timer-digits", Digits).update(text)
        self.query_one("#timer-compact", Static).update(text)
        self.query_one("#timer-status", Static).update(status)

    def _format_stats_panel(self, stats: SessionStats) -> str:
        return "\n".join(
            [
                f"Tiempos: {stats.count}  (DNF: {stats.dnf_count})",
                f"Mejor:   {format_time(stats.best)}",
                f"Peor:    {format_time(stats.worst)}",
                f"Media:   {format_time(stats.mean)}",
                (
                    f"ao5:     {format_time(stats.current_ao5)}"
                    f"  (mejor: {format_time(stats.best_ao5)})"
                ),
                (
                    f"ao12:    {format_time(stats.current_ao12)}"
                    f"  (mejor: {format_time(stats.best_ao12)})"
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
                time_str = "DNF"
            else:
                time_str = format_time(solve.effective_time, plus_two=solve.plus_two)
            table.add_row(
                str(solve.number),
                time_str,
                format_time(solve.ao5),
                format_time(solve.ao12),
            )

        stats = self.db.get_session_stats(self.current_session)
        self.query_one("#stats-panel", Static).update(self._format_stats_panel(stats))
        self.query_one("#stats-strip", Static).update(self._format_stats_strip(stats))

    def _refresh_cube_preview(self) -> None:
        if not self.is_mounted:
            return
        compact = self._size_tier != "size-large"
        preview = render_cube_text(self.current_scramble, compact=compact)
        self.query_one("#cube-preview", Static).update(preview)

    def _next_scramble(self) -> None:
        self.current_scramble = generate_scramble(self.scramble_length)
        self.query_one("#scramble-panel", Static).update(self.current_scramble)
        self._refresh_cube_preview()

    # ------------------------------------------------------------------
    # Timer lifecycle (no busy-wait)
    # ------------------------------------------------------------------

    def _start_inspection(self) -> None:
        self.timer_state = TimerState.INSPECTION
        self._state_started_at = time.perf_counter()
        self._inspection_plus_two = False
        if self._tick_timer is not None:
            self._tick_timer.resume()
        self._set_timer_display(
            f"{self.inspection_seconds:.1f}",
            state_class="-inspection",
            status="Inspección — Espacio para iniciar · Esc para cancelar",
        )

    def _start_running(self) -> None:
        self.timer_state = TimerState.RUNNING
        self._state_started_at = time.perf_counter()
        if self._tick_timer is not None:
            self._tick_timer.resume()
        self._set_timer_display(
            "0.00",
            state_class="-running",
            status="Resolviendo — Espacio para detener · Esc para cancelar",
        )

    def _stop_tick(self) -> None:
        if self._tick_timer is not None:
            self._tick_timer.pause()

    def _on_tick(self) -> None:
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
                        status="Inspección — Espacio para iniciar · Esc para cancelar",
                    )
            elif elapsed < self.inspection_seconds + self.penalty_seconds:
                self._inspection_plus_two = True
                if self._last_display_text != "+2":
                    self._set_timer_display(
                        "+2",
                        state_class="-plus-two",
                        status="Penalización +2 — ¡Inicia ya!",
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
                    status="Inspección agotada (DNF) — Espacio para continuar",
                )
                self._next_scramble()
                self._refresh_solves_and_stats()
        elif self.timer_state is TimerState.RUNNING:
            text = format_time(elapsed)
            if text != self._last_display_text:
                self._set_timer_display(
                    text,
                    state_class="-running",
                    status="Resolviendo — Espacio para detener · Esc para cancelar",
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
        if self.db.get_session(number) is not None:
            self.current_session = number
            session = self.db.get_session(number)
            label = f"{session.number}. {session.name}" if session else str(number)
            self.query_one("#session-compact-label", Static).update(f"Sesión {label}")
            self._refresh_solves_and_stats()

    def action_toggle_timer(self) -> None:
        if isinstance(self.screen, (NewSessionModal, ConfirmModal)):
            return
        if self.timer_state is TimerState.IDLE:
            if self.inspection_seconds > 0:
                self._start_inspection()
            else:
                self._inspection_plus_two = False
                self._start_running()
        elif self.timer_state is TimerState.INSPECTION:
            self._start_running()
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
            self._set_timer_display(
                format_time(solve.effective_time, plus_two=solve.plus_two),
                state_class="-plus-two" if solve.plus_two else None,
                status="Guardado — Espacio para siguiente tiempo",
            )
            self._next_scramble()
            self._refresh_solves_and_stats()

    def action_cancel_timer(self) -> None:
        if not self._timer_is_busy():
            return
        self._stop_tick()
        self.timer_state = TimerState.IDLE
        self._inspection_plus_two = False
        self._set_timer_display("0.00", state_class=None, status="Cancelado — Espacio para iniciar")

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
            self._set_timer_display(
                format_time(updated.effective_time, plus_two=updated.plus_two),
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
            self._set_timer_display(
                format_time(updated.effective_time, plus_two=updated.plus_two),
                state_class="-plus-two" if updated.plus_two else None,
                status="DNF quitado",
            )

    def action_remove_last(self) -> None:
        if self._timer_is_busy():
            return
        if self.db.remove_last_solve(self.current_session):
            self._refresh_solves_and_stats()
            self._set_timer_display(
                "0.00",
                state_class=None,
                status="Último tiempo eliminado — Espacio para iniciar",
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
                "0.00",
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
