"""Large half-block pixel rendering for WCA 3x3 scramble notation."""

from __future__ import annotations

from dataclasses import dataclass

from rich.text import Text

# 3x5 pixel glyphs for the subset of characters used by 3x3 scrambles.
# Each string row uses ``1`` for a lit pixel and ``0`` for an empty one.
_GLYPHS: dict[str, tuple[str, ...]] = {
    "U": ("101", "101", "101", "101", "111"),
    "D": ("110", "101", "101", "101", "110"),
    "L": ("100", "100", "100", "100", "111"),
    "R": ("110", "101", "110", "101", "101"),
    "F": ("111", "100", "110", "100", "100"),
    "B": ("110", "101", "110", "101", "110"),
    "2": ("111", "001", "111", "100", "111"),
    "'": ("1", "1", "0", "0", "0"),
}
_LETTER_COLOR = "#f0f6fc"
_MODIFIER_COLOR = "#00e5ff"
_GLYPH_GAP = 1
_FONT_HEIGHT = 5
_TERMINAL_ROWS_PER_LINE = 3
MAX_ART_LINES = 3


@dataclass(frozen=True)
class _TokenArt:
    bits: tuple[str, ...]
    colors: tuple[str | None, ...]

    @property
    def width(self) -> int:
        return len(self.bits[0])


def _token_art(token: str) -> _TokenArt | None:
    """Convert one move token into pixel rows plus a per-column colour list."""
    glyphs: list[tuple[tuple[str, ...], str]] = []
    for char in token:
        glyph = _GLYPHS.get(char)
        if glyph is None:
            return None
        color = _MODIFIER_COLOR if char in {"'", "2"} else _LETTER_COLOR
        glyphs.append((glyph, color))
    if not glyphs:
        return None

    bits = []
    for row_index in range(_FONT_HEIGHT):
        row_parts = []
        for glyph_index, (glyph, _color) in enumerate(glyphs):
            if glyph_index:
                row_parts.append("0" * _GLYPH_GAP)
            row_parts.append(glyph[row_index])
        bits.append("".join(row_parts))

    colors: list[str | None] = []
    for glyph_index, (glyph, color) in enumerate(glyphs):
        if glyph_index:
            colors.extend([None] * _GLYPH_GAP)
        colors.extend([color] * len(glyph[0]))
    return _TokenArt(tuple(bits), tuple(colors))


def _pack_lines(
    tokens: list[str],
    width: int,
    move_gap: int,
) -> list[list[_TokenArt]] | None:
    """Wrap move tokens into lines that fit within ``width`` columns."""
    lines: list[list[_TokenArt]] = []
    current: list[_TokenArt] = []
    current_width = 0
    for token in tokens:
        art = _token_art(token)
        if art is None or art.width > width:
            return None
        needed = art.width if not current else move_gap + art.width
        if current and current_width + needed > width:
            lines.append(current)
            current = [art]
            current_width = art.width
        else:
            current.append(art)
            current_width += needed
    if current:
        lines.append(current)
    return lines


def _half_block(top: bool, bottom: bool) -> str:
    if top and bottom:
        return "█"
    if top:
        return "▀"
    return "▄" if bottom else " "


def _line_text(line: list[_TokenArt], move_gap: int) -> Text:
    """Render packed tokens as half-block rows with coloured moves."""
    width = sum(art.width for art in line) + move_gap * max(len(line) - 1, 0)
    bits = [""] * _FONT_HEIGHT
    colors: list[str | None] = []
    for index, art in enumerate(line):
        if index:
            for row_index in range(_FONT_HEIGHT):
                bits[row_index] += "0" * move_gap
            colors.extend([None] * move_gap)
        for row_index in range(_FONT_HEIGHT):
            bits[row_index] += art.bits[row_index]
        colors.extend(art.colors)

    result = Text(no_wrap=True)
    for row_index, base in enumerate(range(0, _FONT_HEIGHT, 2)):
        if row_index:
            result.append("\n")
        top_row = bits[base]
        bottom_row = bits[base + 1] if base + 1 < _FONT_HEIGHT else "0" * width
        cells: list[tuple[str, str | None]] = []
        for x in range(width):
            top_pixel = top_row[x] == "1"
            bottom_pixel = bottom_row[x] == "1"
            char = _half_block(top_pixel, bottom_pixel)
            color = colors[x] if top_pixel or bottom_pixel else None
            cells.append((char, color))
        while cells and cells[-1][0] == " ":
            cells.pop()
        for char, color in cells:
            if char == " " or color is None:
                result.append(char)
            else:
                result.append(char, style=f"bold {color}")
    return result


def render_scramble_art(scramble: str, width: int) -> Text | None:
    """Render a scramble as a larger half-block pixel display.

    Returns ``None`` when the available width is too small for a readable
    layout (or the scramble needs more than :data:`MAX_ART_LINES` lines), so
    callers can fall back to plain single-line text.
    """
    tokens = scramble.split()
    if not tokens or width < 8:
        return None
    wide_lines = _pack_lines(tokens, width, 2)
    compact_lines = _pack_lines(tokens, width, 1)
    lines: list[list[_TokenArt]] | None = None
    move_gap = 2
    if wide_lines is not None and len(wide_lines) <= 2:
        lines = wide_lines
    elif compact_lines is not None and len(compact_lines) <= 2:
        lines, move_gap = compact_lines, 1
    elif wide_lines is not None and len(wide_lines) <= MAX_ART_LINES:
        lines = wide_lines
    elif compact_lines is not None and len(compact_lines) <= MAX_ART_LINES:
        lines, move_gap = compact_lines, 1
    if lines is None:
        return None

    result = Text(no_wrap=True)
    for line_index, line in enumerate(lines):
        if line_index:
            result.append("\n")
        result.append_text(_line_text(line, move_gap))
    return result
