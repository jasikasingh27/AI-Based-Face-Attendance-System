"""
tests/test_database.py

Step 1 test suite.

This does NOT touch your real data. Every test runs against
Config.TEST_DATABASE_PATH, which is deleted and recreated fresh
before each test, so tests are repeatable and isolated.

What we're proving here (and what you can say in your viva):
1. init_db() successfully creates all three tables.
2. The `admins` table rejects a duplicate username (UNIQUE).
3. The `students` table rejects a duplicate student_id (UNIQUE).
4. The `attendance` table rejects a second row for the same
   (student_id, date) pair - this is the DB-level duplicate
   attendance prevention required by the project spec.
5. The `attendance` table rejects a row referencing a student_id
   that does not exist in `students` - this proves the foreign key
   constraint is actually being enforced (PRAGMA foreign_keys = ON).

Run with:
    python -m unittest tests.test_database -v
"""

from __future__ import annotations

import sqlite3
import unittest
from pathlib import Path

from app.config import Config
from app.database.db import get_db, init_db, list_tables


class TestDatabaseSchema(unittest.TestCase):

    def setUp(self) -> None:
        # Start every test with a completely clean test database file.
        self.db_path: Path = Config.TEST_DATABASE_PATH
        if self.db_path.exists():
            self.db_path.unlink()
        init_db(self.db_path)

    def tearDown(self) -> None:
        if self.db_path.exists():
            self.db_path.unlink()

    # ------------------------------------------------------------
    # 1. Schema creation
    # ------------------------------------------------------------
    def test_all_tables_created(self) -> None:
        tables = list_tables(self.db_path)
        self.assertIn("admins", tables)
        self.assertIn("students", tables)
        self.assertIn("attendance", tables)

    # ------------------------------------------------------------
    # 2. Admins - unique username
    # ------------------------------------------------------------
    def test_admin_insert_and_unique_username(self) -> None:
        with get_db(self.db_path) as conn:
            conn.execute(
                "INSERT INTO admins (username, password_hash) VALUES (?, ?);",
                ("admin", "dummy_bcrypt_hash_1"),
            )

        # Inserting the same username again must fail.
        with self.assertRaises(sqlite3.IntegrityError):
            with get_db(self.db_path) as conn:
                conn.execute(
                    "INSERT INTO admins (username, password_hash) VALUES (?, ?);",
                    ("admin", "dummy_bcrypt_hash_2"),
                )

    # ------------------------------------------------------------
    # 3. Students - unique student_id
    # ------------------------------------------------------------
    def test_student_insert_and_unique_student_id(self) -> None:
        with get_db(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO students
                    (student_id, name, roll_number, department, semester, email)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                ("CS2026001", "Jassika Singh", "R001", "CSE", 5, "jassika@example.com"),
            )

        with self.assertRaises(sqlite3.IntegrityError):
            with get_db(self.db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO students
                        (student_id, name, roll_number, department, semester, email)
                    VALUES (?, ?, ?, ?, ?, ?);
                    """,
                    # Same student_id, different roll number -> still must fail
                    ("CS2026001", "Someone Else", "R002", "CSE", 5, "other@example.com"),
                )

    # ------------------------------------------------------------
    # 4. Attendance - UNIQUE(student_id, date) prevents duplicates
    # ------------------------------------------------------------
    def test_duplicate_attendance_same_day_rejected(self) -> None:
        with get_db(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO students
                    (student_id, name, roll_number, department, semester, email)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                ("CS2026002", "Aman Kumar", "R003", "CSE", 5, "aman@example.com"),
            )
            conn.execute(
                """
                INSERT INTO attendance
                    (student_id, date, time, status, verification_method, face_distance)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                ("CS2026002", "2026-08-20", "09:42:18", "PRESENT",
                 "FACE_RECOGNITION", 0.42),
            )

        # Second attendance row for the SAME student on the SAME date
        # must be rejected by the UNIQUE(student_id, date) constraint.
        with self.assertRaises(sqlite3.IntegrityError):
            with get_db(self.db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO attendance
                        (student_id, date, time, status, verification_method, face_distance)
                    VALUES (?, ?, ?, ?, ?, ?);
                    """,
                    ("CS2026002", "2026-08-20", "14:10:00", "PRESENT",
                     "FACE_RECOGNITION", 0.38),
                )

    # ------------------------------------------------------------
    # 5. Attendance - foreign key enforcement
    # ------------------------------------------------------------
    def test_attendance_rejects_unknown_student(self) -> None:
        with self.assertRaises(sqlite3.IntegrityError):
            with get_db(self.db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO attendance
                        (student_id, date, time, status, verification_method, face_distance)
                    VALUES (?, ?, ?, ?, ?, ?);
                    """,
                    ("DOES_NOT_EXIST", "2026-08-20", "09:00:00", "PRESENT",
                     "FACE_RECOGNITION", 0.5),
                )

    # ------------------------------------------------------------
    # Bonus: same student, DIFFERENT date should succeed
    # ------------------------------------------------------------
    def test_same_student_different_date_allowed(self) -> None:
        with get_db(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO students
                    (student_id, name, roll_number, department, semester, email)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                ("CS2026003", "Riya Verma", "R004", "CSE", 5, "riya@example.com"),
            )
            conn.execute(
                """
                INSERT INTO attendance
                    (student_id, date, time, status, verification_method, face_distance)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                ("CS2026003", "2026-08-19", "09:00:00", "PRESENT",
                 "FACE_RECOGNITION", 0.40),
            )
            # Different date - should NOT raise.
            conn.execute(
                """
                INSERT INTO attendance
                    (student_id, date, time, status, verification_method, face_distance)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                ("CS2026003", "2026-08-20", "09:05:00", "PRESENT",
                 "FACE_RECOGNITION", 0.44),
            )

        with get_db(self.db_path) as conn:
            count = conn.execute(
                "SELECT COUNT(*) AS c FROM attendance WHERE student_id = ?;",
                ("CS2026003",),
            ).fetchone()["c"]
        self.assertEqual(count, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
