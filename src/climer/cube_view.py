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


def render_cube_ansi(scramble: str = "", *, compact: bool = False) -> str:
    """Render an unfolded 2D ANSI net of the cube after *scramble*.

    Args:
        scramble: Space-separated WCA notation moves (empty string = solved cube).
        compact: When True, uses a narrower ``compact`` facelet style suitable for
            medium/small terminals.
    """
    cube = build_scrambled_cube(scramble)
    if compact:
        return cube.display(facelet="compact").rstrip("\n")
    return cube.display().rstrip("\n")


def render_cube_text(scramble: str = "", *, compact: bool = False) -> Text:
    """Render the 2D cube net as a Rich `Text` object ready for Textual widgets."""
    return Text.from_ansi(render_cube_ansi(scramble, compact=compact))
