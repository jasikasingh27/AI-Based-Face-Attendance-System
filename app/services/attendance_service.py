
from datetime import datetime
import sqlite3

from app.database.db import get_db


def mark_attendance(student_id, similarity):
    """
    Mark attendance for a recognized student.

    Returns:
        (True, message) if attendance is marked.
        (False, message) if attendance cannot be marked.
    """

    now = datetime.now()

    current_date = now.strftime("%Y-%m-%d")
    current_time = now.strftime("%H:%M:%S")

    # Cosine distance = 1 - cosine similarity
    face_distance = 1.0 - float(similarity)

    try:
        with get_db() as conn:

            # Check whether student exists
            student = conn.execute(
                """
                SELECT student_id, name
                FROM students
                WHERE student_id = ?
                """,
                (student_id,)
            ).fetchone()

            if student is None:
                return False, "Student not found."

            # Check existing attendance
            existing = conn.execute(
                """
                SELECT id
                FROM attendance
                WHERE student_id = ? AND date = ?
                """,
                (student_id, current_date)
            ).fetchone()

            if existing is not None:
                return (
                    False,
                    f"Attendance already marked for {student['name']} today."
                )

            # Insert attendance
            conn.execute(
                """
                INSERT INTO attendance
                (
                    student_id,
                    date,
                    time,
                    status,
                    verification_method,
                    face_distance
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    student_id,
                    current_date,
                    current_time,
                    "PRESENT",
                    "FACE_RECOGNITION",
                    face_distance
                )
            )

        return (
            True,
            f"Attendance marked successfully for {student['name']}!"
        )

    except sqlite3.IntegrityError:
        return False, "Attendance has already been marked today."

    except Exception as error:
        return False, f"Attendance error: {error}"
