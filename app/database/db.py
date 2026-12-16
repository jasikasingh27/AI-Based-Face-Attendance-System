"""
app/database/db.py

This module is responsible for:
1. Opening a connection to the local SQLite database.
2. Creating the database schema (tables, constraints, indexes) if it
   does not already exist.

Design notes (important for your viva):
------------------------------------------------------------------
- We use Python's built-in `sqlite3` module - no external DB server,
  no external API, everything runs on the local filesystem.
- `PRAGMA foreign_keys = ON` is set on every connection. SQLite does NOT
  enforce foreign keys by default, so without this line the
  `attendance.student_id -> students.student_id` relationship would be
  silently ignored.
- `UNIQUE(student_id, date)` on the attendance table is what actually
  prevents duplicate attendance at the DATABASE level (not just in
  Python code). Even if a bug in the application logic tried to insert
  a second row for the same student on the same day, SQLite itself
  would reject it with an IntegrityError.
- We store `face_embedding` as a BLOB (raw bytes). In a later step we
  will serialize a NumPy array of floats into bytes before storing it,
  and deserialize it back into a NumPy array when reading it out.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import Config


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    """
    Open a new SQLite connection.

    Args:
        db_path: Optional path override. If not given, the main
            application database from Config is used. Tests pass in
            Config.TEST_DATABASE_PATH instead, so tests never touch
            real data.

    Returns:
        A sqlite3.Connection with foreign keys enabled and rows
        returned as dict-like sqlite3.Row objects (so we can do
        row["student_id"] instead of row[0]).
    """
    path = Path(db_path) if db_path is not None else Config.DATABASE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row

    # SQLite disables foreign key enforcement by default - we turn it on
    # explicitly for every connection.
    connection.execute("PRAGMA foreign_keys = ON;")

    return connection


@contextmanager
def get_db(db_path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    """
    Context-manager version of get_connection(), so callers can write:

        with get_db() as conn:
            conn.execute(...)

    and the connection is automatically committed and closed afterwards,
    even if an exception is raised.
    """
    connection = get_connection(db_path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


# ------------------------------------------------------------------
# Schema definition
# ------------------------------------------------------------------
# Each statement is idempotent (IF NOT EXISTS), so calling init_db()
# multiple times (e.g. every time the app starts) is always safe.
# ------------------------------------------------------------------

CREATE_ADMINS_TABLE = """
CREATE TABLE IF NOT EXISTS admins (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    username        TEXT NOT NULL UNIQUE,
    password_hash   TEXT NOT NULL,
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

CREATE_STUDENTS_TABLE = """
CREATE TABLE IF NOT EXISTS students (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id           TEXT NOT NULL UNIQUE,
    name                 TEXT NOT NULL,
    roll_number          TEXT NOT NULL UNIQUE,
    department           TEXT NOT NULL,
    semester             INTEGER NOT NULL,
    email                TEXT NOT NULL UNIQUE,
    phone                TEXT,
    password_hash        TEXT,
    must_change_password INTEGER NOT NULL DEFAULT 0,
    face_embedding       BLOB,
    created_at           TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

# verification_method example values (used from Step 7 onward):
#   'FACE_RECOGNITION'  - normal successful recognition + liveness pass
#   'MANUAL'            - admin manually marked attendance (edge case handling)
#
# face_distance stores the raw Euclidean distance between the live
# embedding and the matched stored embedding (smaller = more similar).
# It is NOT a probability/confidence percentage - see Step 5 docs.
CREATE_ATTENDANCE_TABLE = """
CREATE TABLE IF NOT EXISTS attendance (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id            TEXT NOT NULL,
    date                  TEXT NOT NULL,
    time                  TEXT NOT NULL,
    status                TEXT NOT NULL DEFAULT 'PRESENT',
    verification_method   TEXT NOT NULL DEFAULT 'FACE_RECOGNITION',
    face_distance         REAL,
    created_at            TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (student_id) REFERENCES students (student_id)
        ON DELETE CASCADE,
    UNIQUE (student_id, date)
);
"""

# Indexes speed up the lookups the app will do most often:
# - "has this student already marked attendance today?" -> (student_id, date)
# - "show all attendance for a given date" (dashboard/reports) -> date
CREATE_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_attendance_student_id ON attendance (student_id);",
    "CREATE INDEX IF NOT EXISTS idx_attendance_date ON attendance (date);",
    "CREATE INDEX IF NOT EXISTS idx_students_roll_number ON students (roll_number);",
]


def init_db(db_path: Path | str | None = None) -> None:
    """
    Create all tables and indexes if they do not already exist.

    Safe to call every time the application starts.
    Preserves existing records and automatically performs schema migrations.
    """
    with get_db(db_path) as conn:
        conn.execute(CREATE_ADMINS_TABLE)
        conn.execute(CREATE_STUDENTS_TABLE)
        conn.execute(CREATE_ATTENDANCE_TABLE)
        for index_sql in CREATE_INDEXES:
            conn.execute(index_sql)

        # Migration: ensure password_hash and must_change_password columns exist on students table
        cursor = conn.execute("PRAGMA table_info(students);")
        columns = [row["name"] for row in cursor.fetchall()]
        if "password_hash" not in columns:
            conn.execute("ALTER TABLE students ADD COLUMN password_hash TEXT;")
        if "must_change_password" not in columns:
            conn.execute("ALTER TABLE students ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0;")

        # Initialize password hashes for existing students without one
        unhashed_students = conn.execute(
            "SELECT student_id, roll_number FROM students WHERE password_hash IS NULL"
        ).fetchall()
        if unhashed_students:
            import bcrypt
            for row in unhashed_students:
                s_id = row["student_id"]
                initial_pwd = str(row["roll_number"] or s_id).strip()
                if not initial_pwd:
                    continue
                hashed = bcrypt.hashpw(initial_pwd.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
                conn.execute(
                    "UPDATE students SET password_hash = ? WHERE student_id = ?",
                    (hashed, s_id)
                )


def list_tables(db_path: Path | str | None = None) -> list[str]:
    """Return the names of all user-defined tables in the database."""
    with get_db(db_path) as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
            "ORDER BY name;"
        ).fetchall()
        return [row["name"] for row in rows]


if __name__ == "__main__":
    # Running `python -m app.database.db` directly initializes the
    # main application database. This is a convenience entry point;
    # the full test suite lives in tests/test_database.py.
    init_db()
    print(f"Database initialized at: {Config.DATABASE_PATH}")
    print(f"Tables created: {list_tables()}")
