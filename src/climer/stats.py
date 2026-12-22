"""Pure statistics calculations and time formatting for speedcubing solves."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

DNF_VALUE = math.inf


@dataclass(frozen=True, slots=True)
class SessionStats:
    """Aggregated statistics computed over a session's effective solve times."""

    count: int
    dnf_count: int
    best: float | None
    worst: float | None
    mean: float | None
    current_ao5: float | None
    current_ao12: float | None
    best_ao5: float | None
    best_ao12: float | None


def _trim_count(size: int) -> int:
    """Return number of best/worst solves dropped for a trimmed average."""
    if size < 3:
        raise ValueError("Trimmed average size must be at least 3.")
    return math.ceil(size * 0.05)


def trimmed_average(times: Sequence[float | None], size: int) -> float | None:
    """Compute the trailing trimmed average of *size* solves.

    Args:
        times: Effective solve times in chronological order (`None` means DNF).
        size: Window size (e.g. 5 for ao5, 12 for ao12).

    Returns:
        - `None` if fewer than *size* solves are available.
        - `math.inf` if the average is a DNF (more DNFs than trimmed slots).
        - The trimmed arithmetic mean otherwise.
    """
    trim = _trim_count(size)
    if len(times) < size:
        return None

    window = [math.inf if t is None else float(t) for t in times[-size:]]
    dnf_count = sum(1 for t in window if math.isinf(t))
    if dnf_count > trim:
        return DNF_VALUE

    window.sort()
    counted = window[trim : size - trim]
    return sum(counted) / len(counted)


def ao5(times: Sequence[float | None]) -> float | None:
    """Compute the trailing average of 5."""
    return trimmed_average(times, 5)


def ao12(times: Sequence[float | None]) -> float | None:
    """Compute the trailing average of 12."""
    return trimmed_average(times, 12)


def best_trimmed_average(times: Sequence[float | None], size: int) -> float | None:
    """Compute the best non-DNF rolling trimmed average of *size* solves."""
    _trim_count(size)
    if len(times) < size:
        return None

    best_val: float | None = None
    for end in range(size, len(times) + 1):
        avg = trimmed_average(times[:end], size)
        if avg is None or math.isinf(avg):
            continue
        if best_val is None or avg < best_val:
            best_val = avg
    return best_val


def session_mean(times: Sequence[float | None]) -> float | None:
    """Compute the arithmetic mean of all non-DNF solves."""
    valid = [float(t) for t in times if t is not None and not math.isinf(t)]
    if not valid:
        return None
    return sum(valid) / len(valid)


def best_time(times: Sequence[float | None]) -> float | None:
    """Return the fastest non-DNF solve time, or `None` if there are none."""
    valid = [float(t) for t in times if t is not None and not math.isinf(t)]
    return min(valid) if valid else None


def worst_time(times: Sequence[float | None]) -> float | None:
    """Return the slowest non-DNF solve time, or `None` if there are none."""
    valid = [float(t) for t in times if t is not None and not math.isinf(t)]
    return max(valid) if valid else None


def compute_session_stats(times: Sequence[float | None]) -> SessionStats:
    """Compute summary statistics for a chronological sequence of solves."""
    dnf_count = sum(1 for t in times if t is None or math.isinf(t))
    return SessionStats(
        count=len(times),
        dnf_count=dnf_count,
        best=best_time(times),
        worst=worst_time(times),
        mean=session_mean(times),
        current_ao5=ao5(times),
        current_ao12=ao12(times),
        best_ao5=best_trimmed_average(times, 5),
        best_ao12=best_trimmed_average(times, 12),
    )


def format_time(
    seconds: float | None,
    *,
    plus_two: bool = False,
    dnf: bool = False,
    missing: str = "—",
    precision: int = 2,
) -> str:
    """Format a solve time or average for terminal display."""
    if dnf:
        return "DNF"
    if seconds is None:
        return missing
    if math.isinf(seconds):
        return "DNF"

    minutes, rem = divmod(seconds, 60)
    minutes_int = int(minutes)
    if minutes_int > 0:
        width = 3 + precision  # e.g. "05.23" -> width 5 for precision=2
        formatted = f"{minutes_int}:{rem:0{width}.{precision}f}"
    else:
        formatted = f"{rem:.{precision}f}"

    if plus_two:
        return f"{formatted}+"
    return formatted
