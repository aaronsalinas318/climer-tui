"""Unit tests for pure statistics calculations and time formatting."""

from __future__ import annotations

import math

import pytest

from climer.stats import (
    ao5,
    ao12,
    best_time,
    best_trimmed_average,
    compute_session_stats,
    format_time,
    session_mean,
    trimmed_average,
    worst_time,
)


def test_ao5_insufficient_solves() -> None:
    assert ao5([]) is None
    assert ao5([10.0, 11.0, 12.0, 13.0]) is None


def test_ao5_drops_best_and_worst() -> None:
    # Sorted: 8.0 (drop), 10.0, 11.0, 12.0, 20.0 (drop) -> mean = 11.0
    times = [12.0, 8.0, 20.0, 10.0, 11.0]
    assert ao5(times) == pytest.approx(11.0)


def test_ao5_uses_only_last_five_solves() -> None:
    # Regression test for legacy dbO.py bug when >= 11 solves existed.
    prefix = [100.0] * 12
    tail = [10.0, 12.0, 14.0, 16.0, 18.0]  # trimmed mean = (12 + 14 + 16) / 3 = 14.0
    assert ao5(prefix + tail) == pytest.approx(14.0)


def test_ao5_single_dnf_is_dropped_as_worst() -> None:
    times = [10.0, 11.0, 12.0, 13.0, None]
    # Sorted: 10.0 (drop), 11.0, 12.0, 13.0, inf (drop) -> mean = 12.0
    assert ao5(times) == pytest.approx(12.0)


def test_ao5_two_dnfs_is_dnf() -> None:
    times = [10.0, None, 12.0, None, 14.0]
    result = ao5(times)
    assert result is not None
    assert math.isinf(result)


def test_ao12_insufficient_and_valid() -> None:
    assert ao12([10.0] * 11) is None
    # 1..12 -> drop 1 and 12 -> mean(2..11) = 6.5
    times = [float(i) for i in range(1, 13)]
    assert ao12(times) == pytest.approx(6.5)


def test_ao12_dnf_rules() -> None:
    one_dnf = [10.0] * 11 + [None]
    assert ao12(one_dnf) == pytest.approx(10.0)

    two_dnfs = [10.0] * 10 + [None, None]
    result = ao12(two_dnfs)
    assert result is not None
    assert math.isinf(result)


def test_trimmed_average_rejects_small_window() -> None:
    with pytest.raises(ValueError):
        trimmed_average([1.0, 2.0], 2)


def test_best_worst_and_mean_ignore_dnfs() -> None:
    times = [15.0, None, 9.5, 11.5]
    assert best_time(times) == pytest.approx(9.5)
    assert worst_time(times) == pytest.approx(15.0)
    assert session_mean(times) == pytest.approx(12.0)

    only_dnfs: list[float | None] = [None, None]
    assert best_time(only_dnfs) is None
    assert worst_time(only_dnfs) is None
    assert session_mean(only_dnfs) is None


def test_best_trimmed_average_skips_dnf_windows() -> None:
    times = [
        None, None, 10.0, 10.0, 10.0,  # window 1: DNF
        8.0, 9.0, 10.0, 11.0, 12.0,    # best window [10, 10, 10, 8, 9] -> (9+10+10)/3
    ]
    assert best_trimmed_average(times, 5) == pytest.approx(29.0 / 3.0)


def test_compute_session_stats() -> None:
    times = [10.0, 12.0, 11.0, 9.0, 13.0, None]
    stats = compute_session_stats(times)
    assert stats.count == 6
    assert stats.dnf_count == 1
    assert stats.best == pytest.approx(9.0)
    assert stats.worst == pytest.approx(13.0)
    assert stats.mean == pytest.approx(11.0)
    assert stats.current_ao5 == pytest.approx(12.0)  # [12, 11, 9, 13, DNF] -> drop 9 & DNF
    assert stats.best_ao5 == pytest.approx(11.0)
    assert stats.current_ao12 is None
    assert stats.best_ao12 is None


def test_format_time() -> None:
    assert format_time(None) == "—"
    assert format_time(math.inf) == "DNF"
    assert format_time(12.34, dnf=True) == "DNF"
    assert format_time(9.05) == "9.05"
    assert format_time(9.05, plus_two=True) == "9.05+"
    assert format_time(65.09) == "1:05.09"
    assert format_time(125.4, plus_two=True) == "2:05.40+"
