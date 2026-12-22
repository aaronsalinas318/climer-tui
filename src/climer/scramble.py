"""Scramble generation for 3x3 twisty puzzles."""

from __future__ import annotations

import random

# Grouped by opposite-face axis: 0=(U, D), 1=(L, R), 2=(F, B)
_AXES: tuple[tuple[str, str], ...] = (
    ("U", "D"),
    ("L", "R"),
    ("F", "B"),
)
_FACE_TO_AXIS: dict[str, int] = {
    face: axis_idx for axis_idx, pair in enumerate(_AXES) for face in pair
}
_FACES: tuple[str, ...] = tuple(_FACE_TO_AXIS.keys())
_MODIFIERS: tuple[str, ...] = ("", "'", "2")


def generate_scramble(length: int = 20, rng: random.Random | None = None) -> str:
    """Generate a random-move 3x3 scramble without redundant consecutive moves.

    Avoids repeating the same face consecutively and avoids patterns like ``R L R``
    where a move immediately revisits a face on the same axis.
    """
    if length < 0:
        raise ValueError("Scramble length cannot be negative.")
    if length == 0:
        return ""

    source = rng if rng is not None else random
    moves: list[str] = []
    last_face: str | None = None
    prev_face: str | None = None

    while len(moves) < length:
        candidates = []
        for face in _FACES:
            if face == last_face:
                continue
            if (
                last_face is not None
                and prev_face is not None
                and _FACE_TO_AXIS[face] == _FACE_TO_AXIS[last_face] == _FACE_TO_AXIS[prev_face]
            ):
                continue
            candidates.append(face)

        face = source.choice(candidates)
        modifier = source.choice(_MODIFIERS)
        moves.append(f"{face}{modifier}")
        prev_face, last_face = last_face, face

    return " ".join(moves)
