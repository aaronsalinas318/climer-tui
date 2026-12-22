"""Rainbow ASCII/Unicode banner, isometric 3D cube, and gradient helpers."""

from __future__ import annotations

import colorsys

from rich.text import Text

# Crisp 3D isometric Rubik's cube using standard box-drawing diagonals (7 lines).
ISOMETRIC_CUBE_LINES: tuple[str, ...] = (
    "       ╱‾‾‾╲      ",
    "     ╱╱  ╱╲  ╲    ",
    "   ╱╱  ╱    ╲  ╲  ",
    "   │╲  ╲    ╱  │  ",
    "   │  ╲  ╲╱  ╱ │  ",
    "    ╲  ╲____╱ ╱   ",
    "      ╲______╱    ",
)

# Clean crisp 4-line block font spelling "timerCLI".
LOGO_LINES: tuple[str, ...] = (
    "▀█▀ █ █▄ ▄█ █▀▀ █▀▄  ▄▀▀ █   ▀█▀",
    " █  █ █ ▀ █ █▀▀ █▀▄ █    █    █ ",
    " █  █ █   █ █   █▀▄ █    █    █ ",
    " ▀  ▀ ▀   ▀ ▀▀▀ ▀ ▀  ▀▀▀ ▀▀▀ ▀▀▀",
)


def _hsv_hex(hue: float, saturation: float = 0.88, value: float = 1.0) -> str:
    """Convert normalized HSV values to a `#rrggbb` hex color string."""
    r, g, b = colorsys.hsv_to_rgb(hue % 1.0, saturation, value)
    return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"


def apply_rainbow_lines(
    lines: list[str] | tuple[str, ...],
    *,
    start_hue: float = 0.0,
    end_hue: float = 0.85,
    bold: bool = True,
) -> Text:
    """Apply a smooth horizontal rainbow true-color gradient across text lines."""
    width = max((len(line) for line in lines), default=1)
    denom = max(width - 1, 1)
    result = Text(no_wrap=True)

    for row_idx, line in enumerate(lines):
        if row_idx > 0:
            result.append("\n")
        for col_idx, ch in enumerate(line):
            if ch == " ":
                result.append(ch)
            else:
                t = col_idx / denom
                color = _hsv_hex(start_hue + (end_hue - start_hue) * t)
                style = f"bold {color}" if bold else color
                result.append(ch, style=style)
    return result


def rainbow_border_line(width: int, *, top: bool) -> Text:
    """Render a rounded top or bottom box-drawing line with a rainbow gradient."""
    inner = max(width - 2, 0)
    left_ch, right_ch = ("╭", "╮") if top else ("╰", "╯")
    line = f"{left_ch}{'─' * inner}{right_ch}"
    return apply_rainbow_lines([line], start_hue=0.98, end_hue=0.52, bold=False)


def render_isometric_cube() -> Text:
    """Render the glowing diagonal rainbow isometric 3D Rubik's cube art."""
    height = len(ISOMETRIC_CUBE_LINES)
    width = max(len(line) for line in ISOMETRIC_CUBE_LINES)
    denom = max(width + height - 2, 1)
    result = Text(no_wrap=True)

    for row_idx, line in enumerate(ISOMETRIC_CUBE_LINES):
        if row_idx > 0:
            result.append("\n")
        for col_idx, ch in enumerate(line):
            if ch == " ":
                result.append(ch)
            else:
                t = (col_idx + row_idx) / denom
                color = _hsv_hex(0.50 - 0.65 * t, saturation=0.9, value=1.0)
                result.append(ch, style=f"bold {color}")
    return result


def render_logo() -> Text:
    """Render the rainbow block ASCII title ``timerCLI``."""
    return apply_rainbow_lines(LOGO_LINES, start_hue=0.0, end_hue=0.82, bold=True)


def render_shortcuts_bar() -> Text:
    """Render the cyan-accented shortcuts bar without Rich markup swallowing `[K]`."""
    items = (
        ("[Q]", "uit"),
        ("[P]", "lus 2"),
        ("[D]", "NF"),
        ("[E]", "rase Session"),
        ("[R]", "emove Time"),
        ("[C]", "ube 2D"),
        ("[N]", "ew"),
    )
    bar = Text(no_wrap=True)
    for idx, (key, label) in enumerate(items):
        if idx > 0:
            bar.append(" | ", style="#6e7681")
        bar.append(key, style="bold #00e5ff")
        bar.append(label, style="#e6edf3")
    return bar


def render_header_metadata(
    *,
    session_label: str,
    valid_solves: int,
    total_solves: int,
    version: str,
) -> Text:
    """Render subtitle and live session metadata beneath the logo."""
    meta = Text()
    meta.append(f"CLImer v{version}", style="bold #e6edf3")
    meta.append("  •  ", style="#6e7681")
    meta.append("Textual TUI\n", style="#00e5ff")
    meta.append("Session: ", style="#8b949e")
    meta.append(session_label, style="bold #00e5ff")
    meta.append("  |  ", style="#6e7681")
    meta.append("3x3x3", style="#e6edf3")
    meta.append("  |  ", style="#6e7681")
    meta.append(f"Solves: {valid_solves}/{total_solves}", style="#e6edf3")
    return meta
