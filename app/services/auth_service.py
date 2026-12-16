
import sqlite3
import bcrypt
import secrets

from app.database.db import get_db, init_db


def generate_temporary_password(length=8):
    """
    Generate a secure, random temporary password containing uppercase,
    lowercase, and numeric characters.
    """
    chars = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789"
    while True:
        pwd = "".join(secrets.choice(chars) for _ in range(length))
        if any(c.islower() for c in pwd) and any(c.isupper() for c in pwd) and any(c.isdigit() for c in pwd):
            return pwd


def hash_password(password):
    """Convert a password into a secure hash."""
    password_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt()
    password_hash = bcrypt.hashpw(password_bytes, salt)
    return password_hash.decode("utf-8")


def verify_password(password, stored_hash):
    """Check whether a password matches its stored hash."""
    if not password or not stored_hash:
        return False
    try:
        password_bytes = password.encode("utf-8")
        hash_bytes = stored_hash.encode("utf-8") if isinstance(stored_hash, str) else stored_hash
        return bcrypt.checkpw(password_bytes, hash_bytes)
    except Exception:
        return False


def register_admin(username, password):
    """Create a new admin account."""
    username = username.strip()

    if not username or not password:
        return False, "Username and password are required."

    if len(password) < 8:
        return False, "Password must be at least 8 characters long."

    init_db()
    password_hash = hash_password(password)

    try:
        with get_db() as conn:
            conn.execute(
                """
                INSERT INTO admins (username, password_hash)
                VALUES (?, ?)
                """,
                (username, password_hash),
            )
        return True, "Admin registered successfully."

    except sqlite3.IntegrityError:
        return False, "This username already exists."


def login_admin(username, password):
    """Verify admin login credentials."""
    username = username.strip()

    if not username or not password:
        return False, "Username and password are required."

    with get_db() as conn:
        admin = conn.execute(
            "SELECT password_hash FROM admins WHERE username = ?",
            (username,),
        ).fetchone()

    if admin is None:
        return False, "Invalid username or password."

    if verify_password(password, admin["password_hash"]):
        return True, "Login successful."

    return False, "Invalid username or password."


def login_student(student_id, password):
    """
    Verify student login credentials using Student ID and password.
    Returns:
        (success: bool, message: str, student_dict_or_None: dict | None)
    """
    student_id = (student_id or "").strip()
    password = password or ""

    if not student_id or not password:
        return False, "Student ID and password are required.", None

    with get_db() as conn:
        student = conn.execute(
            """
            SELECT id, student_id, name, roll_number, department,
                   semester, email, phone, password_hash, must_change_password,
                   face_embedding, created_at
            FROM students
            WHERE student_id = ? COLLATE NOCASE
            """,
            (student_id,),
        ).fetchone()

    if student is None:
        return False, "Invalid Student ID or password.", None

    student_data = dict(student)

    # 1. Verify against existing bcrypt hash
    if student["password_hash"]:
        if verify_password(password, student["password_hash"]):
            return True, "Login successful.", student_data

        return False, "Invalid Student ID or password.", None

    # 2. If student has no password hash yet (e.g. legacy desktop entry), allow initial roll number once and hash it
    roll = str(student["roll_number"] or "").strip()
    if roll and password == roll:
        new_hash = hash_password(password)
        with get_db() as conn:
            conn.execute(
                "UPDATE students SET password_hash = ? WHERE student_id = ?",
                (new_hash, student["student_id"]),
            )
        return True, "Login successful.", student_data

    return False, "Invalid Student ID or password.", None


def change_student_password(student_id, current_password, new_password):
    """
    Verify student's current temporary/existing password and update to a permanent new password.
    Sets must_change_password to 0.
    """
    student_id = (student_id or "").strip()
    current_password = current_password or ""
    new_password = (new_password or "").strip()

    if not student_id or not current_password or not new_password:
        return False, "All password fields are required."

    if len(new_password) < 6:
        return False, "New password must be at least 6 characters long."

    if new_password == current_password:
        return False, "New password must be different from current password."

    with get_db() as conn:
        student = conn.execute(
            """SELECT password_hash, roll_number FROM students
               WHERE student_id = ? COLLATE NOCASE""",
            (student_id,)
        ).fetchone()

    if student is None:
        return False, "Student account not found."

    # Validate current password
    valid_current = False
    if student["password_hash"] and verify_password(current_password, student["password_hash"]):
        valid_current = True
    elif not student["password_hash"] and (current_password == str(student["roll_number"]) or current_password == student_id):
        valid_current = True

    if not valid_current:
        return False, "Incorrect current temporary password."

    new_hash = hash_password(new_password)
    with get_db() as conn:
        conn.execute(
            """UPDATE students
               SET password_hash = ?, must_change_password = 0
               WHERE student_id = ? COLLATE NOCASE""",
            (new_hash, student_id)
        )

    return True, "Password updated successfully."


def set_student_password(student_id, new_password, must_change=0):
    """Set or update password for a student."""
    student_id = (student_id or "").strip()
    if not student_id or not new_password:
        return False, "Student ID and password are required."

    if len(new_password) < 6:
        return False, "Password must be at least 6 characters long."

    pwd_hash = hash_password(new_password)
    with get_db() as conn:
        cursor = conn.execute(
            "UPDATE students SET password_hash = ?, must_change_password = ? WHERE student_id = ?",
            (pwd_hash, must_change, student_id),
        )
        if cursor.rowcount == 0:
            return False, "Student not found."

    return True, "Password updated successfully."


def get_student_by_id(student_id):
    """Fetch student information dictionary by Student ID."""
    student_id = (student_id or "").strip()
    if not student_id:
        return None

    with get_db() as conn:
        student = conn.execute(
            """
            SELECT id, student_id, name, roll_number, department,
                   semester, email, phone, password_hash, must_change_password,
                   face_embedding, created_at
            FROM students
            WHERE student_id = ? COLLATE NOCASE
            """,
            (student_id,),
        ).fetchone()

    return dict(student) if student else None

