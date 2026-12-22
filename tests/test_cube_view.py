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

    # Facelets are colour blocks only (no U/D/F/B/L/R letters).
    assert not any(char.isalpha() for char in rich_full.plain)
    assert not any(char.isalpha() for char in rich_compact.plain)
    assert not any(char.isalpha() for char in render_cube_text("").plain)
    # Each 3x3 face is a 9-cell block with stickers glued together, and a
    # single plain space separates neighbouring faces.
    assert "\x1b[0;0m \x1b[48;2;" in full
    plain_lines = rich_full.plain.splitlines()
    assert len(plain_lines) == 9
    assert len(plain_lines[0]) == 19  # 10 indent + 9-cell face
    assert len(plain_lines[3]) == 39  # 4 faces of 9 cells + 3 gaps
    line_starts = []
    offset = 0
    for line in plain_lines:
        line_starts.append(offset)
        offset += len(line) + 1
    top_spans = [
        span for span in rich_full.spans
        if line_starts[0] <= span.start < line_starts[1]
    ]
    assert len(top_spans) == 3
    # Top face sits over the second middle-row face (after 9 cells + 1 gap).
    assert top_spans[0].start - line_starts[0] == 10
    assert top_spans[-1].end - line_starts[0] == 19
    for left, right in zip(top_spans, top_spans[1:], strict=False):
        assert right.start == left.end
    middle_spans = [
        span for span in rich_full.spans
        if line_starts[3] <= span.start < line_starts[4]
    ]
    assert len(middle_spans) == 12
    for index, (left, right) in enumerate(
        zip(middle_spans, middle_spans[1:], strict=False), start=1
    ):
        if index % 3 == 0:
            assert right.start == left.end + 1
        else:
            assert right.start == left.end
    assert all(not any(char.isalpha() for char in line) for line in plain_lines)
