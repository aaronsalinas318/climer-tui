"""Unit tests for the procedural 3D Braille/ASCII Rubik's cube renderer."""

from __future__ import annotations

import math

from rich.text import Text

from climer.ascii_cube import INITIAL_YAW, render_ascii_cube


def test_render_ascii_cube_shape_and_non_empty() -> None:
    cube = render_ascii_cube(INITIAL_YAW)
    assert isinstance(cube, Text)
    lines = cube.plain.splitlines()
    assert len(lines) == 9
    assert all(len(line) == 24 for line in lines)
    assert any(char != " " for char in cube.plain)
    # Only spaces, newlines and Braille cell glyphs are used, never face letters.
    assert all(
        char in {" ", "\n"} or 0x2800 <= ord(char) <= 0x28FF for char in cube.plain
    )
    assert not any(char.isalpha() for char in cube.plain)


def test_render_ascii_cube_uses_multiple_coloured_faces() -> None:
    cube = render_ascii_cube(INITIAL_YAW)
    styles = {str(span.style) for span in cube.spans}
    assert len(styles) >= 3
    assert all(style.startswith("#") for style in styles)


def test_render_ascii_cube_rotates_deterministically() -> None:
    first = render_ascii_cube(0.55)
    assert render_ascii_cube(0.55).plain == first.plain
    assert render_ascii_cube(0.95).plain != first.plain
    assert render_ascii_cube(0.55 + math.pi / 4).plain != first.plain
    # A quarter turn keeps the cube silhouette but changes the face colours.
    quarter = render_ascii_cube(0.55 + math.pi / 2)
    assert quarter.plain == first.plain
    assert [(span.start, span.end, str(span.style)) for span in quarter.spans] != [
        (span.start, span.end, str(span.style)) for span in first.spans
    ]


def test_render_ascii_cube_never_exceeds_canvas() -> None:
    for yaw in (-math.pi, -math.pi / 2, 0.0, 0.55, math.pi / 2, math.pi, 4.2):
        cube = render_ascii_cube(yaw)
        lines = cube.plain.splitlines()
        assert len(lines) == 9
        assert all(len(line) == 24 for line in lines)
        assert any(char != " " for char in cube.plain)
