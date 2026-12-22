"""Allow launching CLImer via `python -m climer`."""

from __future__ import annotations

from climer.app import ClimerApp


def main() -> None:
    ClimerApp().run()


if __name__ == "__main__":
    main()
