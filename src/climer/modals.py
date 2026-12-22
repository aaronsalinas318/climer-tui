"""Modal dialogs for creating and deleting CLImer sessions."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Static


class NewSessionModal(ModalScreen[str | None]):
    """Prompt the user for a new session name."""

    BINDINGS = [Binding("escape", "cancel", "Cancelar")]

    def __init__(self, session_number: int) -> None:
        super().__init__()
        self.session_number = session_number

    def compose(self) -> ComposeResult:
        with Vertical(id="modal-dialog"):
            yield Label(f"Nueva sesión #{self.session_number}", id="modal-title")
            yield Input(placeholder="Ej. 3x3, OH, BLD...", id="session-name-input")
            yield Static("", id="modal-error")
            with Horizontal(id="modal-buttons"):
                yield Button("Crear", variant="primary", id="btn-confirm")
                yield Button("Cancelar", id="btn-cancel")

    def on_mount(self) -> None:
        self.query_one("#session-name-input", Input).focus()

    def _submit(self) -> None:
        name = self.query_one("#session-name-input", Input).value.strip()
        if not name:
            self.query_one("#modal-error", Static).update("Escribe un nombre válido.")
            return
        self.dismiss(name)

    def on_input_submitted(self, _: Input.Submitted) -> None:
        self._submit()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-confirm":
            self._submit()
        else:
            self.dismiss(None)

    def action_cancel(self) -> None:
        self.dismiss(None)


class ConfirmModal(ModalScreen[bool]):
    """Ask for yes/no confirmation before a destructive action."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancelar"),
        Binding("n", "cancel", "No"),
        Binding("y", "confirm", "Sí"),
        Binding("s", "confirm", "Sí"),
    ]

    def __init__(self, title: str, message: str, confirm_label: str = "Eliminar") -> None:
        super().__init__()
        self._title = title
        self._message = message
        self._confirm_label = confirm_label

    def compose(self) -> ComposeResult:
        with Vertical(id="modal-dialog"):
            yield Label(self._title, id="modal-title")
            yield Static(self._message, id="modal-message")
            with Horizontal(id="modal-buttons"):
                yield Button(self._confirm_label, variant="error", id="btn-confirm")
                yield Button("Cancelar", id="btn-cancel")

    def on_mount(self) -> None:
        self.query_one("#btn-cancel", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "btn-confirm")

    def action_confirm(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)
