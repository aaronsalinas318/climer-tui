"""Procedural 3D ASCII/braille Rubik's cube decoration for the hero header.

The cube is our own lightweight 3D renderer: a real six-face Rubik's cube
made of 54 coloured stickers gets rotated, back-face culled, z-buffered and
projected onto a high-resolution Braille dot canvas, then drawn with true-color
foregrounds on a black background. It uses only Python's standard library plus
Rich's ``Text``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from rich.text import Text

Vec3 = tuple[float, float, float]


@dataclass(frozen=True)
class _Face:
    normal: Vec3
    u_axis: Vec3
    v_axis: Vec3
    color: str


# Rubik's cube colours (white top, yellow bottom, green front, blue back,
# red right, orange left).
_FACES: tuple[_Face, ...] = (
    _Face((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), "#00c853"),
    _Face((0.0, 0.0, -1.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), "#2979ff"),
    _Face((1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), "#ff3b30"),
    _Face((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), "#ff9500"),
    _Face((0.0, 1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, -1.0), "#f5f5f5"),
    _Face((0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), "#ffd500"),
)

_LIGHT_RAW: Vec3 = (-0.25, 0.55, 0.80)
_LIGHT_LEN = math.sqrt(sum(component * component for component in _LIGHT_RAW))
_LIGHT: Vec3 = tuple(component / _LIGHT_LEN for component in _LIGHT_RAW)  # type: ignore[assignment]

# Initial pose: front (green), left (orange) and top (white) faces visible.
INITIAL_YAW = 0.55
INITIAL_PITCH = 0.46
ROTATION_SPEED = 0.36

_STICKER_GAP = 0.065
_SCALE_FACTOR = 0.88
_HALF_EXTENT = 2.9

_BRAILLE_BITS: dict[tuple[int, int], int] = {
    (0, 0): 0x01,
    (0, 1): 0x02,
    (0, 2): 0x04,
    (0, 3): 0x40,
    (1, 0): 0x08,
    (1, 1): 0x10,
    (1, 2): 0x20,
    (1, 3): 0x80,
}


def _rotate(point: Vec3, yaw: float, pitch: float) -> Vec3:
    """Rotate a 3D point around Y (yaw) then X (pitch)."""
    x, y, z = point
    cos_y, sin_y = math.cos(yaw), math.sin(yaw)
    x, z = x * cos_y + z * sin_y, -x * sin_y + z * cos_y
    cos_p, sin_p = math.cos(pitch), math.sin(pitch)
    y, z = y * cos_p - z * sin_p, y * sin_p + z * cos_p
    return x, y, z


def _shade_color(color: str, luminance: float) -> str:
    """Scale a ``#rrggbb`` colour by a luminance factor."""
    factor = 0.55 + 0.45 * luminance
    red = min(255, int(int(color[1:3], 16) * factor))
    green = min(255, int(int(color[3:5], 16) * factor))
    blue = min(255, int(int(color[5:7], 16) * factor))
    return f"#{red:02x}{green:02x}{blue:02x}"


def _rasterize_cube(yaw: float, pitch: float, width: int, height: int) -> list[list[str | None]]:
    """Return the shaded colour of each Braille dot pixel, or None if empty."""
    depth_buffer = [[-math.inf] * width for _ in range(height)]
    color_buffer: list[list[str | None]] = [[None] * width for _ in range(height)]
    scale = _SCALE_FACTOR * min(width, height) / _HALF_EXTENT
    center_x = width / 2.0
    center_y = height / 2.0

    for face in _FACES:
        normal = _rotate(face.normal, yaw, pitch)
        face_center = _rotate(face.normal, yaw, pitch)
        # Orthographic camera with fixed view distance for culling/perspective
        # feel; view vector points from face toward the camera on +Z.
        view = (-face_center[0], -face_center[1], 4.5 - face_center[2])
        if sum(a * b for a, b in zip(normal, view, strict=True)) <= 0:
            continue

        diffuse = max(0.0, sum(a * b for a, b in zip(normal, _LIGHT, strict=True)))
        luminance = min(1.0, 0.38 + 0.72 * diffuse)
        shaded = _shade_color(face.color, luminance)

        steps = (-1.0, -1.0 / 3.0, 1.0 / 3.0, 1.0)
        for row in range(3):
            for col in range(3):
                u0 = steps[col] + _STICKER_GAP
                u1 = steps[col + 1] - _STICKER_GAP
                v0 = steps[2 - row] + _STICKER_GAP
                v1 = steps[3 - row] - _STICKER_GAP
                corners = []
                for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1)):
                    point = tuple(
                        face.normal[axis] + u * face.u_axis[axis] + v * face.v_axis[axis]
                        for axis in range(3)
                    )
                    x, y, z = _rotate(point, yaw, pitch)  # type: ignore[arg-type]
                    corners.append((center_x + x * scale, center_y - y * scale, z))

                for triangle in (
                    (corners[0], corners[1], corners[2]),
                    (corners[0], corners[2], corners[3]),
                ):
                    p0, p1, p2 = triangle
                    x0, y0, z0 = p0
                    x1, y1, z1 = p1
                    x2, y2, z2 = p2
                    denominator = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
                    if abs(denominator) < 1e-9:
                        continue
                    min_x = max(0, math.floor(min(x0, x1, x2)))
                    max_x = min(width - 1, math.ceil(max(x0, x1, x2)))
                    min_y = max(0, math.floor(min(y0, y1, y2)))
                    max_y = min(height - 1, math.ceil(max(y0, y1, y2)))
                    for pixel_y in range(min_y, max_y + 1):
                        sample_y = pixel_y + 0.5
                        for pixel_x in range(min_x, max_x + 1):
                            sample_x = pixel_x + 0.5
                            weight0 = (
                                (y1 - y2) * (sample_x - x2) + (x2 - x1) * (sample_y - y2)
                            ) / denominator
                            weight1 = (
                                (y2 - y0) * (sample_x - x2) + (x0 - x2) * (sample_y - y2)
                            ) / denominator
                            weight2 = 1.0 - weight0 - weight1
                            if weight0 < -1e-6 or weight1 < -1e-6 or weight2 < -1e-6:
                                continue
                            depth = weight0 * z0 + weight1 * z1 + weight2 * z2
                            if depth > depth_buffer[pixel_y][pixel_x]:
                                depth_buffer[pixel_y][pixel_x] = depth
                                color_buffer[pixel_y][pixel_x] = shaded
    return color_buffer


def render_ascii_cube(
    yaw: float = INITIAL_YAW,
    pitch: float = INITIAL_PITCH,
    *,
    cols: int = 24,
    rows: int = 9,
) -> Text:
    """Render a rotating 3D Rubik's cube as a true-colour Braille ASCII canvas.

    Args:
        yaw: Rotation around the vertical axis in radians.
        pitch: Tilt around the horizontal axis in radians.
        cols: Width of the rendered widget in terminal columns.
        rows: Height of the rendered widget in terminal rows.
    """
    cols = max(cols, 4)
    rows = max(rows, 2)
    dot_width = cols * 2
    dot_height = rows * 4
    pixels = _rasterize_cube(yaw, pitch, dot_width, dot_height)

    result = Text(no_wrap=True)
    for cell_y in range(rows):
        if cell_y:
            result.append("\n")
        for cell_x in range(cols):
            mask = 0
            color_counts: dict[str, int] = {}
            for dy in range(4):
                for dx in range(2):
                    color = pixels[cell_y * 4 + dy][cell_x * 2 + dx]
                    if color is not None:
                        mask |= _BRAILLE_BITS[(dx, dy)]
                        color_counts[color] = color_counts.get(color, 0) + 1
            if mask == 0:
                result.append(" ")
            else:
                dominant = max(color_counts, key=color_counts.__getitem__)
                result.append(chr(0x2800 + mask), style=dominant)
    return result
