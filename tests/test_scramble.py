"""Unit tests for 3x3 scramble generation."""

from __future__ import annotations

import random

import pytest

from climer.scramble import _FACE_TO_AXIS, generate_scramble


def test_scramble_default_length_and_valid_tokens() -> None:
    scramble = generate_scramble(rng=random.Random(42))
    tokens = scramble.split()
    assert len(tokens) == 20
    for token in tokens:
        assert token[0] in {"U", "D", "L", "R", "F", "B"}
        assert token[1:] in {"", "'", "2"}


def test_scramble_zero_and_negative_length() -> None:
    assert generate_scramble(0) == ""
    with pytest.raises(ValueError):
        generate_scramble(-1)


def test_scramble_no_redundant_moves() -> None:
    rng = random.Random(12345)
    for _ in range(50):
        tokens = generate_scramble(length=40, rng=rng).split()
        faces = [t[0] for t in tokens]
        for i in range(1, len(faces)):
            assert faces[i] != faces[i - 1], f"Repeated face in {tokens}"
        for i in range(2, len(faces)):
            axes = {
                _FACE_TO_AXIS[faces[i - 2]],
                _FACE_TO_AXIS[faces[i - 1]],
                _FACE_TO_AXIS[faces[i]],
            }
            assert len(axes) > 1, f"Redundant axis sequence in {tokens}"


def test_scramble_is_deterministic_with_seeded_rng() -> None:
    first = generate_scramble(20, rng=random.Random(7))
    second = generate_scramble(20, rng=random.Random(7))
    assert first == second
