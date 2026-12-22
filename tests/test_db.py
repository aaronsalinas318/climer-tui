"""Unit tests for SQLite persistence layer (`climer.db`)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from climer.db import Database


@pytest.fixture
def db() -> Database:
    database = Database(":memory:")
    yield database
    database.close()


def test_sessions_crud(db: Database) -> None:
    assert db.get_sessions() == []
    assert db.next_session_number() == 1

    s1 = db.ensure_default_session("3x3")
    assert s1.number == 1
    assert s1.name == "3x3"
    assert db.next_session_number() == 2

    db.add_session(2, "OH")
    assert [s.name for s in db.get_sessions()] == ["3x3", "OH"]

    with pytest.raises(ValueError):
        db.add_session(3, "   ")

    assert db.delete_session(2) is True
    assert db.delete_session(99) is False
    assert [s.number for s in db.get_sessions()] == [1]


def test_delete_session_cascades_solves(db: Database) -> None:
    db.add_session(1, "3x3")
    db.add_session(2, "2x2")
    db.add_solve(1, 10.0)
    db.add_solve(2, 3.0)

    db.delete_session(2)
    assert len(db.get_solves(1)) == 1
    assert db.get_solves(2) == []


def test_plus_two_and_dnf_are_scoped_to_session(db: Database) -> None:
    # Regression test for legacy dbO.py bug missing `AND session = ?`.
    db.add_session(1, "3x3")
    db.add_session(2, "4x4")
    db.add_solve(1, 10.0)
    db.add_solve(2, 40.0)

    updated = db.toggle_plus_two(1)
    assert updated is not None
    assert updated.plus_two is True
    assert updated.effective_time == pytest.approx(12.0)

    # Session 2 solve #1 must remain untouched.
    s2_solve = db.get_solves(2)[0]
    assert s2_solve.plus_two is False
    assert s2_solve.effective_time == pytest.approx(40.0)

    # Toggling +2 back off restores the exact raw time.
    reverted = db.toggle_plus_two(1)
    assert reverted is not None
    assert reverted.plus_two is False
    assert reverted.effective_time == pytest.approx(10.0)

    # DNF can be toggled on and back off without losing the original time.
    dnf_solve = db.toggle_dnf(1)
    assert dnf_solve is not None
    assert dnf_solve.dnf is True
    assert dnf_solve.effective_time is None
    assert db.get_solves(2)[0].dnf is False

    undnf_solve = db.toggle_dnf(1)
    assert undnf_solve is not None
    assert undnf_solve.dnf is False
    assert undnf_solve.effective_time == pytest.approx(10.0)


def test_empty_session_mutations_are_safe(db: Database) -> None:
    db.add_session(1, "3x3")
    assert db.toggle_plus_two(1) is None
    assert db.toggle_dnf(1) is None
    assert db.remove_last_solve(1) is False


def test_plus_two_on_dnf_does_not_crash(db: Database) -> None:
    db.add_session(1, "3x3")
    db.add_solve(1, 12.0, dnf=True)
    toggled = db.toggle_plus_two(1)
    assert toggled is not None
    assert toggled.dnf is True
    assert toggled.plus_two is True
    assert toggled.effective_time is None

    # Removing DNF reveals the +2 time cleanly.
    undnf = db.toggle_dnf(1)
    assert undnf is not None
    assert undnf.effective_time == pytest.approx(14.0)


def test_remove_last_solve_only_removes_from_target_session(db: Database) -> None:
    db.add_session(1, "3x3")
    db.add_session(2, "BLD")
    db.add_solve(1, 10.0)
    db.add_solve(1, 12.0)
    db.add_solve(2, 60.0)

    assert db.remove_last_solve(1) is True
    assert [s.raw_time for s in db.get_solves(1)] == [10.0]
    assert [s.raw_time for s in db.get_solves(2)] == [60.0]


def test_stored_averages_and_live_stats(db: Database) -> None:
    db.add_session(1, "3x3")
    for t in [10.0, 12.0, 11.0, 9.0, 13.0]:
        latest = db.add_solve(1, t)
    assert latest.ao5 == pytest.approx(11.0)
    assert latest.ao12 is None
    assert latest.avg == pytest.approx(11.0)

    # Toggling +2 on the last solve updates its stored ao5/avg.
    updated = db.toggle_plus_two(1)
    assert updated is not None
    # [10, 12, 11, 9, 15] -> drop 9 and 15 -> mean = 11.0
    assert updated.ao5 == pytest.approx(11.0)
    assert updated.avg == pytest.approx(11.4)

    stats = db.get_session_stats(1)
    assert stats.count == 5
    assert stats.current_ao5 == pytest.approx(11.0)
    assert stats.mean == pytest.approx(11.4)


def test_legacy_schema_migration(tmp_path: Path) -> None:
    legacy_file = tmp_path / "legacy.db"
    conn = sqlite3.connect(legacy_file)
    conn.execute("CREATE TABLE SESSIONS(sessionNumber INTEGER PRIMARY KEY, name TEXT);")
    conn.execute(
        """CREATE TABLE TIMES(
            number INTEGER,
            session INT NOT NULL,
            time REAL,
            plusTwo INTEGER,
            date TEXT,
            scramble TEXT,
            ao5 REAL,
            ao12 REAL,
            avg REAL,
            FOREIGN KEY (session) REFERENCES SESSIONS (sessionNumber) ON DELETE CASCADE
        );"""
    )
    conn.execute("INSERT INTO SESSIONS VALUES (1, 'Legacy');")
    conn.execute("INSERT INTO TIMES VALUES (1, 1, 14.5, 1, '2020-01-01', 'R U', 0, 0, 1);")
    conn.execute("INSERT INTO TIMES VALUES (2, 1, NULL, 0, '2020-01-02', 'F D', 0, 0, 1);")
    conn.commit()
    conn.close()

    with Database(legacy_file, migrate_legacy=False) as migrated:
        solves = {s.number: s for s in migrated.get_solves(1)}
        # Legacy +2 time had 2.0 baked in; migration normalizes raw_time back to 12.5.
        assert solves[1].raw_time == pytest.approx(12.5)
        assert solves[1].plus_two is True
        assert solves[1].dnf is False
        assert solves[1].effective_time == pytest.approx(14.5)

        assert solves[2].raw_time is None
        assert solves[2].dnf is True
        assert solves[2].effective_time is None
        # Legacy DNF with no stored raw time stays DNF safely when toggled.
        assert migrated.toggle_dnf(1).dnf is True
