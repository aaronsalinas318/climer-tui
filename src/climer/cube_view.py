"""2D Rubik's cube state simulation and terminal rendering via cubing-algs."""

from __future__ import annotations

from cubing_algs import Algorithm, VCube
from rich.text import Text


def build_scrambled_cube(scramble: str = "") -> VCube:
    """Return a 3x3 `VCube` with *scramble* applied."""
    cube = VCube()
    cleaned = scramble.strip()
    if cleaned:
        cube.rotate(Algorithm.parse_moves(cleaned))
    return cube


def cube_state(scramble: str = "") -> str:
    """Return the 54-character facelet state string after applying *scramble*."""
    return build_scrambled_cube(scramble).state


def _add_gaps_between_facelets(ansi: str) -> str:
    """Keep stickers glued inside each 3x3 face and add one gap between faces."""
    if "\x1b[" not in ansi:
        return ansi
    lines = []
    for line in ansi.splitlines():
        if not line:
            lines.append(line)
            continue
        leading = len(line) - len(line.lstrip(" "))
        if leading:
            # Indented rows (top/bottom faces) span one 3x3 face of 9 cells;
            # shift by one column per preceding face gap to stay centred.
            line = " " * (leading + leading // 9) + line[leading:]
        parts = line.split("\x1b[48;2;")
        if len(parts) == 1:
            lines.append(line)
            continue
        rebuilt = [parts[0]]
        for index, part in enumerate(parts[1:]):
            # Separate faces (every third sticker) with a plain space, while
            # stickers within the same 3x3 face stay contiguous.
            if index and index % 3 == 0:
                rebuilt.append(" " + "\x1b[48;2;" + part)
            else:
                rebuilt.append("\x1b[48;2;" + part)
        lines.append("".join(rebuilt))
    return "\n".join(lines)


def render_cube_ansi(scramble: str = "", *, compact: bool = False) -> str:
    """Render an unfolded 2D ANSI net of the cube after *scramble*.

    Facelets are shown as colour blocks only, never as face letters.

    Args:
        scramble: Space-separated WCA notation moves (empty string = solved cube).
        compact: When True, uses a narrower coloured-square style suitable for
            medium/small terminals.
    """
    cube = build_scrambled_cube(scramble)
    if compact:
        return cube.display(facelet="compact").rstrip("\n")
    unlettered = cube.display(facelet="unlettered").rstrip("\n")
    return _add_gaps_between_facelets(unlettered)


def render_cube_text(scramble: str = "", *, compact: bool = False) -> Text:
    """Render the 2D cube net as a Rich `Text` object ready for Textual widgets."""
    return Text.from_ansi(render_cube_ansi(scramble, compact=compact))
