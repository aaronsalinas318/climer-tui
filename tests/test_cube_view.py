"""Unit tests for cubing-algs 2D Rubik's cube simulation and rendering."""

from __future__ import annotations

from rich.text import Text

from climer.cube_view import (
    build_scrambled_cube,
    cube_state,
    render_cube_ansi,
    render_cube_text,
)


def test_solved_cube_state_and_length() -> None:
    cube = build_scrambled_cube("")
    assert cube.is_solved
    assert len(cube_state("")) == 54


def test_scramble_changes_state_and_inverse_solves() -> None:
    solved = cube_state("")
    scrambled = cube_state("R U R' U'")
    assert scrambled != solved
    assert cube_state("R U R' U' U R U' R'") == solved


def test_render_cube_ansi_and_compact() -> None:
    full = render_cube_ansi("R U R' U'")
    compact = render_cube_ansi("R U R' U'", compact=True)

    assert "\x1b[" in full
    assert "\x1b[" in compact
    assert len(full.splitlines()) == 9
    assert len(compact.splitlines()) == 9

    rich_full = render_cube_text("R U R' U'")
    rich_compact = render_cube_text("R U R' U'", compact=True)
    assert isinstance(rich_full, Text)
    assert isinstance(rich_compact, Text)
    assert rich_compact.cell_len <= rich_full.cell_len
