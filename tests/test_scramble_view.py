"""Unit tests for large half-block scramble rendering."""

from __future__ import annotations

from rich.text import Text

from climer.scramble_view import render_scramble_art

_SCRAMBLE = "D2 U' L' F' R U' D' B2 U2 F' D2 U' L U2 B R2 D' U2 R' F2"


def test_render_scramble_art_uses_half_block_pixel_glyphs() -> None:
    art = render_scramble_art(_SCRAMBLE, 70)
    assert isinstance(art, Text)
    lines = art.plain.splitlines()
    assert len(lines) == 6
    assert all(len(line) <= 70 for line in lines)
    assert all(char in {" ", "\n", "█", "▀", "▄"} for char in art.plain)
    assert not any(char.isalpha() for char in art.plain)
    # Face letters are white and modifiers are highlighted cyan.
    styles = {str(span.style) for span in art.spans}
    assert "bold #f0f6fc" in styles
    assert "bold #00e5ff" in styles


def test_render_scramble_art_wraps_to_more_lines_when_narrower() -> None:
    wide = render_scramble_art(_SCRAMBLE, 70)
    narrow = render_scramble_art(_SCRAMBLE, 50)
    assert wide is not None
    assert narrow is not None
    assert len(wide.plain.splitlines()) == 6
    assert len(narrow.plain.splitlines()) == 9
    assert max(len(line) for line in narrow.plain.splitlines()) <= 50


def test_render_scramble_art_falls_back_when_unusable() -> None:
    assert render_scramble_art("", 50) is None
    assert render_scramble_art("R2 X'", 50) is None
    assert render_scramble_art(_SCRAMBLE, 45) is None
    assert render_scramble_art(" ".join(["R U"] * 25), 50) is None


def test_render_scramble_art_handles_short_scramble() -> None:
    art = render_scramble_art("R U R' U'", 30)
    assert art is not None
    lines = art.plain.splitlines()
    assert len(lines) == 3
    assert max(len(line) for line in lines) <= 30
    assert any(char in {"█", "▀", "▄"} for char in art.plain)
