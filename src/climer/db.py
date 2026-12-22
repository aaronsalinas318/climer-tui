"""SQLite persistence layer for CLImer sessions and solves."""

from __future__ import annotations

import datetime as dt
import math
import shutil
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from platformdirs import user_data_path

from climer.stats import SessionStats, ao5, ao12, compute_session_stats

APP_NAME = "climer"
DB_FILENAME = "times.db"


@dataclass(frozen=True, slots=True)
class Session:
    """Represents a timer session."""

    number: int
    name: str


@dataclass(frozen=True, slots=True)
class Solve:
    """Represents a single recorded solve.

    `raw_time` holds the unpenalized stopwatch time in seconds (`None` only for
    legacy DNF records whose original time was not stored).
    """

    number: int
    session: int
    raw_time: float | None
    plus_two: bool
    dnf: bool
    date: str
    scramble: str
    ao5: float | None = None
    ao12: float | None = None
    avg: float | None = None

    @property
    def effective_time(self) -> float | None:
        """Return effective time in seconds including +2, or `None` if DNF."""
        if self.dnf or self.raw_time is None:
            return None
        return self.raw_time + (2.0 if self.plus_two else 0.0)


def default_db_path() -> Path:
    """Return the platform-standard user data path for `times.db`."""
    return user_data_path(appname=APP_NAME) / DB_FILENAME


def legacy_db_path() -> Path:
    """Return the legacy `resources/times.db` path relative to the repo root."""
    return Path(__file__).resolve().parents[2] / "resources" / DB_FILENAME


def _to_db_float(value: float | None) -> float | None:
    """Convert non-finite averages (DNF=`math.inf`) to SQLite `NULL`."""
    if value is None or math.isinf(value) or math.isnan(value):
        return None
    return float(value)


class Database:
    """Clean SQLite repository for CLImer sessions and solves."""

    def __init__(self, path: str | Path | None = None, *, migrate_legacy: bool = True) -> None:
        if path is None:
            target = default_db_path()
            if migrate_legacy and not target.exists():
                old = legacy_db_path()
                if old.is_file():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(old, target)
            self.path: Path | str = target
        elif str(path) == ":memory:":
            self.path = ":memory:"
        else:
            self.path = Path(path)

        if isinstance(self.path, Path):
            self.path.parent.mkdir(parents=True, exist_ok=True)

        self.conn = sqlite3.connect(str(self.path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._init_schema()

    def close(self) -> None:
        """Close the underlying SQLite connection."""
        self.conn.close()

    def __enter__(self) -> Database:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _init_schema(self) -> None:
        """Create tables if missing and migrate legacy schema cleanly."""
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS SESSIONS (
                sessionNumber INTEGER PRIMARY KEY,
                name TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS TIMES (
                number INTEGER NOT NULL,
                session INTEGER NOT NULL,
                time REAL,
                plusTwo INTEGER NOT NULL DEFAULT 0,
                dnf INTEGER NOT NULL DEFAULT 0,
                date TEXT NOT NULL DEFAULT '',
                scramble TEXT NOT NULL DEFAULT '',
                ao5 REAL,
                ao12 REAL,
                avg REAL,
                PRIMARY KEY (session, number),
                FOREIGN KEY (session) REFERENCES SESSIONS (sessionNumber) ON DELETE CASCADE
            );
            """
        )

        # Migrate legacy TIMES table (lacked `dnf` column and baked +2 into `time`).
        columns = {
            row["name"] for row in self.conn.execute("PRAGMA table_info(TIMES)").fetchall()
        }
        if "dnf" not in columns:
            with self.conn:
                self.conn.execute("ALTER TABLE TIMES ADD COLUMN dnf INTEGER NOT NULL DEFAULT 0")
                self.conn.execute("UPDATE TIMES SET dnf = 1 WHERE time IS NULL")
                self.conn.execute(
                    "UPDATE TIMES SET time = MAX(0.0, time - 2.0) "
                    "WHERE plusTwo = 1 AND time IS NOT NULL"
                )
        self.conn.commit()

    # ------------------------------------------------------------------
    # Sessions
    # ------------------------------------------------------------------

    def get_sessions(self) -> list[Session]:
        """Return all sessions ordered by session number."""
        rows = self.conn.execute(
            "SELECT sessionNumber, name FROM SESSIONS ORDER BY sessionNumber ASC"
        ).fetchall()
        return [Session(number=int(row["sessionNumber"]), name=str(row["name"])) for row in rows]

    def get_session(self, session_number: int) -> Session | None:
        """Return a session by number, or `None` if it does not exist."""
        row = self.conn.execute(
            "SELECT sessionNumber, name FROM SESSIONS WHERE sessionNumber = ?",
            (int(session_number),),
        ).fetchone()
        if row is None:
            return None
        return Session(number=int(row["sessionNumber"]), name=str(row["name"]))

    def add_session(self, session_number: int, name: str) -> Session:
        """Create a new session with the given number and name."""
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Session name cannot be empty.")
        num = int(session_number)
        with self.conn:
            self.conn.execute(
                "INSERT INTO SESSIONS (sessionNumber, name) VALUES (?, ?)",
                (num, clean_name),
            )
        return Session(number=num, name=clean_name)

    def ensure_default_session(self, name: str = "3x3") -> Session:
        """Ensure session 1 exists so fresh installs have a ready session."""
        existing = self.get_session(1)
        if existing is not None:
            return existing
        return self.add_session(1, name)

    def delete_session(self, session_number: int) -> bool:
        """Delete a session and all its solves (via ON DELETE CASCADE)."""
        with self.conn:
            cursor = self.conn.execute(
                "DELETE FROM SESSIONS WHERE sessionNumber = ?",
                (int(session_number),),
            )
        return cursor.rowcount > 0

    def next_session_number(self) -> int:
        """Return the lowest positive integer not yet used as a session number."""
        used = {s.number for s in self.get_sessions()}
        candidate = 1
        while candidate in used:
            candidate += 1
        return candidate

    # ------------------------------------------------------------------
    # Solves
    # ------------------------------------------------------------------

    @staticmethod
    def _row_to_solve(row: sqlite3.Row) -> Solve:
        return Solve(
            number=int(row["number"]),
            session=int(row["session"]),
            raw_time=float(row["time"]) if row["time"] is not None else None,
            plus_two=bool(row["plusTwo"]),
            dnf=bool(row["dnf"]),
            date=str(row["date"] or ""),
            scramble=str(row["scramble"] or ""),
            ao5=float(row["ao5"]) if row["ao5"] is not None else None,
            ao12=float(row["ao12"]) if row["ao12"] is not None else None,
            avg=float(row["avg"]) if row["avg"] is not None else None,
        )

    def get_solves(self, session_number: int, *, limit: int | None = None) -> list[Solve]:
        """Return solves for a session ordered newest-first."""
        if limit is not None:
            rows = self.conn.execute(
                """
                SELECT number, session, time, plusTwo, dnf, date, scramble, ao5, ao12, avg
                FROM TIMES
                WHERE session = ?
                ORDER BY number DESC
                LIMIT ?
                """,
                (int(session_number), int(limit)),
            ).fetchall()
        else:
            rows = self.conn.execute(
                """
                SELECT number, session, time, plusTwo, dnf, date, scramble, ao5, ao12, avg
                FROM TIMES
                WHERE session = ?
                ORDER BY number DESC
                """,
                (int(session_number),),
            ).fetchall()
        return [self._row_to_solve(row) for row in rows]

    def _get_solves_chronological(self, session_number: int) -> list[Solve]:
        rows = self.conn.execute(
            """
            SELECT number, session, time, plusTwo, dnf, date, scramble, ao5, ao12, avg
            FROM TIMES
            WHERE session = ?
            ORDER BY number ASC
            """,
            (int(session_number),),
        ).fetchall()
        return [self._row_to_solve(row) for row in rows]

    def _get_last_solve(self, session_number: int) -> Solve | None:
        solves = self.get_solves(session_number, limit=1)
        return solves[0] if solves else None

    def add_solve(
        self,
        session_number: int,
        raw_time: float | None,
        *,
        scramble: str = "",
        plus_two: bool = False,
        dnf: bool = False,
        date: dt.datetime | str | None = None,
    ) -> Solve:
        """Insert a new solve into a session and store its rolling averages."""
        session_num = int(session_number)
        if raw_time is None:
            dnf = True
        elif raw_time < 0:
            raise ValueError("Solve time cannot be negative.")

        if isinstance(date, dt.datetime):
            date_str = date.isoformat(timespec="seconds")
        elif isinstance(date, str):
            date_str = date
        else:
            date_str = dt.datetime.now().isoformat(timespec="seconds")

        existing = self._get_solves_chronological(session_num)
        next_number = (existing[-1].number + 1) if existing else 1
        effective_list = [s.effective_time for s in existing]
        new_effective = None if (dnf or raw_time is None) else raw_time + (2.0 if plus_two else 0.0)
        effective_list.append(new_effective)

        cur_ao5 = ao5(effective_list)
        cur_ao12 = ao12(effective_list)
        cur_stats = compute_session_stats(effective_list)

        with self.conn:
            self.conn.execute(
                """
                INSERT INTO TIMES
                    (number, session, time, plusTwo, dnf, date, scramble, ao5, ao12, avg)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    next_number,
                    session_num,
                    None if raw_time is None else float(raw_time),
                    int(bool(plus_two)),
                    int(bool(dnf)),
                    date_str,
                    scramble,
                    _to_db_float(cur_ao5),
                    _to_db_float(cur_ao12),
                    _to_db_float(cur_stats.mean),
                ),
            )

        return Solve(
            number=next_number,
            session=session_num,
            raw_time=None if raw_time is None else float(raw_time),
            plus_two=bool(plus_two),
            dnf=bool(dnf),
            date=date_str,
            scramble=scramble,
            ao5=_to_db_float(cur_ao5),
            ao12=_to_db_float(cur_ao12),
            avg=_to_db_float(cur_stats.mean),
        )

    def _recalculate_trailing_averages(self, session_number: int) -> None:
        """Recompute stored ao5/ao12/avg for the most recent solve in a session."""
        solves = self._get_solves_chronological(session_number)
        if not solves:
            return
        effective = [s.effective_time for s in solves]
        latest = solves[-1]
        cur_ao5 = ao5(effective)
        cur_ao12 = ao12(effective)
        cur_stats = compute_session_stats(effective)
        self.conn.execute(
            """
            UPDATE TIMES
            SET ao5 = ?, ao12 = ?, avg = ?
            WHERE session = ? AND number = ?
            """,
            (
                _to_db_float(cur_ao5),
                _to_db_float(cur_ao12),
                _to_db_float(cur_stats.mean),
                int(session_number),
                latest.number,
            ),
        )

    def remove_last_solve(self, session_number: int) -> bool:
        """Delete the most recent solve in a session without LIMIT in DELETE."""
        session_num = int(session_number)
        with self.conn:
            cursor = self.conn.execute(
                """
                DELETE FROM TIMES
                WHERE session = ?
                  AND number = (SELECT MAX(number) FROM TIMES WHERE session = ?)
                """,
                (session_num, session_num),
            )
        return cursor.rowcount > 0

    def toggle_plus_two(self, session_number: int) -> Solve | None:
        """Toggle the +2 penalty on the most recent solve in a session."""
        last = self._get_last_solve(session_number)
        if last is None:
            return None
        new_plus_two = not last.plus_two
        with self.conn:
            self.conn.execute(
                "UPDATE TIMES SET plusTwo = ? WHERE session = ? AND number = ?",
                (int(new_plus_two), last.session, last.number),
            )
            self._recalculate_trailing_averages(last.session)
        return self._get_last_solve(last.session)

    def toggle_dnf(self, session_number: int) -> Solve | None:
        """Toggle DNF on the most recent solve in a session."""
        last = self._get_last_solve(session_number)
        if last is None:
            return None
        # Cannot un-DNF a legacy solve whose original raw_time was lost (NULL).
        if last.dnf and last.raw_time is None:
            return last
        new_dnf = not last.dnf
        with self.conn:
            self.conn.execute(
                "UPDATE TIMES SET dnf = ? WHERE session = ? AND number = ?",
                (int(new_dnf), last.session, last.number),
            )
            self._recalculate_trailing_averages(last.session)
        return self._get_last_solve(last.session)

    def get_session_stats(self, session_number: int) -> SessionStats:
        """Compute full live statistics for a session."""
        solves = self._get_solves_chronological(session_number)
        return compute_session_stats([s.effective_time for s in solves])
