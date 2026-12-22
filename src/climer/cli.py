"""Command-line entry point for CLImer."""

from __future__ import annotations

import argparse
import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from climer import __version__
from climer.app import ClimerApp

DEFAULT_INSPECTION_SECONDS = 15.0


def _positive_session(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("la sesión debe ser un número entero") from exc
    if number < 1:
        raise argparse.ArgumentTypeError("la sesión debe ser >= 1")
    return number


def _non_negative_seconds(value: str) -> float:
    try:
        seconds = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("los segundos deben ser un número") from exc
    if not math.isfinite(seconds) or seconds < 0:
        raise argparse.ArgumentTypeError("los segundos deben ser un número finito >= 0")
    return seconds


@dataclass(frozen=True, slots=True)
class CliOptions:
    """Parsed command-line options for launching the Textual application."""

    session: int = 1
    inspection_seconds: float = DEFAULT_INSPECTION_SECONDS
    db_path: Path | None = None


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the ``climer`` command."""
    parser = argparse.ArgumentParser(
        prog="climer",
        description="CLImer: temporizador de cubo Rubik para terminal.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--session",
        type=_positive_session,
        default=1,
        metavar="N",
        help="sesión inicial (por defecto: 1)",
    )
    inspection = parser.add_mutually_exclusive_group()
    inspection.add_argument(
        "--no-inspection",
        action="store_true",
        help="desactiva el tiempo de inspección de 15 segundos",
    )
    inspection.add_argument(
        "--inspection-seconds",
        type=_non_negative_seconds,
        default=None,
        metavar="SEGUNDOS",
        help=f"duración de la inspección (por defecto: {DEFAULT_INSPECTION_SECONDS:g})",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=None,
        metavar="RUTA",
        help="ruta personalizada para la base de datos SQLite (times.db)",
    )
    return parser


def parse_args(argv: Sequence[str] | None = None) -> CliOptions:
    """Parse command-line arguments into validated :class:`CliOptions`."""
    args = build_parser().parse_args(argv)
    if args.no_inspection:
        inspection_seconds = 0.0
    elif args.inspection_seconds is not None:
        inspection_seconds = args.inspection_seconds
    else:
        inspection_seconds = DEFAULT_INSPECTION_SECONDS
    return CliOptions(
        session=args.session,
        inspection_seconds=inspection_seconds,
        db_path=args.db_path,
    )


def main(argv: Sequence[str] | None = None) -> None:
    """Parse arguments and launch the CLImer TUI."""
    options = parse_args(argv)
    app = ClimerApp(
        db_path=options.db_path,
        initial_session=options.session,
        inspection_seconds=options.inspection_seconds,
    )
    app.run()
