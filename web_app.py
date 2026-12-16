import base64
import binascii
import cv2
import numpy as np
import os
from functools import wraps

from datetime import datetime
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
    session
)

from app.config import Config
from app.database.db import get_db, init_db
from app.services.auth_service import (
    login_admin,
    login_student,
    hash_password,
    generate_temporary_password,
    change_student_password
)
from app.ai.face_detector import FaceDetector
from app.ai.face_recognizer import FaceRecognizer
from app.ai.live_recognition import LiveFaceRecognition


app = Flask(__name__)
secret_key = os.getenv("SECRET_KEY", "").strip()
if not secret_key:
    raise RuntimeError(
        "SECRET_KEY environment variable is required. "
        "Set SECRET_KEY in your .env file or environment before starting the app."
    )
app.secret_key = secret_key

# Initialize database schema and ensure migrations are applied
init_db()


# ==========================================
# CONTEXT PROCESSOR & AUTH GUARDS
# ==========================================

@app.context_processor
def inject_user_context():
    return {
        "current_user": {
            "is_authenticated": session.get("logged_in", False),
            "role": session.get("role"),
            "username": session.get("username", "Guest"),
            "student_id": session.get("student_id"),
        }
    }


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("logged_in"):
            flash("Please sign in as an Administrator.", "warning")
            return redirect(url_for("login", next=request.path))
        if session.get("role") != "admin":
            flash("Access denied: Administrator privileges required.", "error")
            return redirect(url_for("student_dashboard"))
        return f(*args, **kwargs)
    return decorated_function


def student_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("logged_in"):
            flash("Please sign in to access your student account.", "warning")
            return redirect(url_for("login", next=request.path))
        if session.get("role") != "student":
            flash("Access restricted to student accounts.", "warning")
            return redirect(url_for("home"))
        return f(*args, **kwargs)
    return decorated_function


# ==========================================
# AUTHENTICATION ROUTES
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():
    # If already authenticated, redirect to appropriate view
    if session.get("logged_in"):
        if session.get("role") == "admin":
            return redirect(url_for("home"))
        elif session.get("role") == "student":
            return redirect(url_for("student_dashboard"))

    active_tab = request.args.get("role", "admin")

    if request.method == "POST":
        login_type = request.form.get("login_type", "admin").strip().lower()

        if login_type == "admin":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")

            success, message = login_admin(username, password)

            if success:
                session.clear()
                session["logged_in"] = True
                session["role"] = "admin"
                session["username"] = username

                flash("Welcome back, Administrator!", "success")
                next_url = request.args.get("next")
                if next_url and next_url.startswith("/") and not next_url.startswith("//"):
                    return redirect(next_url)
                return redirect(url_for("home"))
            else:
                flash(message, "error")
                return render_template(
                    "login.html",
                    active_tab="admin",
                    username=username
                )

        elif login_type == "student":
            student_id = request.form.get("student_id", "").strip()
            password = request.form.get("password", "")

            success, message, student_data = login_student(student_id, password)

            if success and student_data:
                session.clear()
                session["logged_in"] = True
                session["role"] = "student"
                session["student_id"] = student_data["student_id"]
                session["username"] = student_data["name"]

                # If student must change password, redirect to change-password page
                if student_data.get("must_change_password"):
                    flash("Please change your temporary password.", "warning")
                    return redirect(url_for("change_password"))

                flash(f"Welcome, {student_data['name']}!", "success")
                next_url = request.args.get("next")
                if next_url and next_url.startswith("/") and not next_url.startswith("//"):
                    return redirect(next_url)
                return redirect(url_for("student_dashboard"))
            else:
                flash(message, "error")
                return render_template(
                    "login.html",
                    active_tab="student",
                    student_id=student_id
                )

    return render_template("login.html", active_tab=active_tab)


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out successfully.", "info")
    return redirect(url_for("login"))


@app.route("/change-password", methods=["GET", "POST"])
def change_password():
    # Ensure student is logged in
    if not session.get("logged_in") or session.get("role") != "student":
        flash("Please log in as a student to change password.", "warning")
        return redirect(url_for("login"))

    if request.method == "POST":
        current_pwd = request.form.get("current_password", "").strip()
        new_pwd = request.form.get("new_password", "").strip()
        student_id = session.get("student_id")
        success, message = login_student(student_id, current_pwd)[0:2]  # verify current password using login_student
        if not success:
            flash("Current password is incorrect.", "error")
            return render_template("change_password.html")
        # Update password
        changed, change_msg = change_student_password(student_id, current_pwd, new_pwd)
        if changed:
            flash("Password updated successfully.", "success")
            return redirect(url_for("student_dashboard"))
        else:
            flash(change_msg, "error")
            return render_template("change_password.html")
    return render_template("change_password.html")


# ==========================================
# STUDENT PORTAL (STUDENT ACCESS ONLY)
# ==========================================

@app.route("/student/dashboard")
@student_required
def student_dashboard():
    student_id = session.get("student_id")
    selected_date = request.args.get("date", "").strip()

    with get_db() as conn:
        student = conn.execute(
            """SELECT student_id, name, roll_number, department,
                      semester, email, phone, face_embedding, created_at
               FROM students
               WHERE student_id = ?""",
            (student_id,)
        ).fetchone()

        if student is None:
            session.clear()
            flash("Student profile not found. Please log in again.", "error")
            return redirect(url_for("login"))

        query = """
            SELECT date, time, status, verification_method, face_distance
            FROM attendance
            WHERE student_id = ?
        """
        params = [student_id]

        if selected_date:
            query += " AND date = ?"
            params.append(selected_date)

        query += " ORDER BY date DESC, time DESC"
        records = conn.execute(query, params).fetchall()

        present_days = conn.execute(
            """SELECT COUNT(*) FROM attendance
               WHERE student_id = ? AND status = 'PRESENT'""",
            (student_id,)
        ).fetchone()[0]

        total_session_dates = conn.execute(
            "SELECT COUNT(DISTINCT date) FROM attendance"
        ).fetchone()[0]

        absent_days = max(total_session_dates - present_days, 0)
        attendance_rate = (
            round((present_days / total_session_dates) * 100, 1)
            if total_session_dates > 0 else (100.0 if present_days > 0 else 0.0)
        )

    return render_template(
        "student_dashboard.html",
        student=student,
        records=records,
        present_days=present_days,
        absent_days=absent_days,
        attendance_rate=attendance_rate,
        selected_date=selected_date
    )


# ==========================================
# AI MODELS FOR FACE ENROLLMENT
# ==========================================

face_detector = None
face_recognizer = None


def load_ai_models():
    global face_detector, face_recognizer

    if face_detector is None:
        face_detector = FaceDetector()

    if face_recognizer is None:
        face_recognizer = FaceRecognizer()


# ==========================================
# LIVE ATTENDANCE SYSTEM
# ==========================================

live_system = None
match_streaks = {}


def load_live_system():
    global live_system

    if live_system is None:
        live_system = LiveFaceRecognition()

    return live_system


# ==========================================
# DASHBOARD (ADMIN ACCESS ONLY)
# ==========================================

@app.route("/")
@admin_required
def home():

    today = datetime.now().strftime("%Y-%m-%d")

    with get_db() as conn:

        total_students = conn.execute(
            "SELECT COUNT(*) FROM students"
        ).fetchone()[0]

        present_today = conn.execute(
            """SELECT COUNT(*) FROM attendance
               WHERE date = ? AND status = 'PRESENT'""",
            (today,)
        ).fetchone()[0]

    absent_today = max(total_students - present_today, 0)

    attendance_rate = (
        round((present_today / total_students) * 100, 1)
        if total_students > 0 else 0
    )

    return render_template(
        "index.html",
        total_students=total_students,
        present_today=present_today,
        absent_today=absent_today,
        attendance_rate=attendance_rate
    )


# ==========================================
# STUDENT LIST (ADMIN ACCESS ONLY)
# ==========================================

@app.route("/students")
@admin_required
def students():

    with get_db() as conn:

        student_list = conn.execute(
            """SELECT student_id, name, roll_number,
                      department, semester, email
               FROM students
               ORDER BY name"""
        ).fetchall()

    return render_template(
        "students.html",
        students=student_list
    )


# ==========================================
# ADD STUDENT (ADMIN ACCESS ONLY)
# ==========================================

@app.route("/students/add", methods=["GET", "POST"])
@admin_required
def add_student():

    if request.method == "POST":

        student_id = request.form.get("student_id", "").strip()
        name = request.form.get("name", "").strip()
        roll_number = request.form.get("roll_number", "").strip()
        department = request.form.get("department", "").strip()
        semester_text = request.form.get("semester", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "").strip()

        if not all([
            student_id,
            name,
            roll_number,
            department,
            semester_text,
            email
        ]):

            flash(
                "Please fill in all required fields.",
                "error"
            )

            return redirect(url_for("add_student"))

        try:

            semester = int(semester_text)

            if semester < 1:
                raise ValueError

        except ValueError:

            flash(
                "Semester must be a positive whole number.",
                "error"
            )

            return redirect(url_for("add_student"))

        # Password handling: if custom password entered, validate minimum length; otherwise default to roll_number
        if password:
            if len(password) < 6:
                flash(
                    "Password must be at least 6 characters long.",
                    "error"
                )
                return redirect(url_for("add_student"))
            password_to_hash = password
        else:
            password_to_hash = roll_number

        password_hash = hash_password(password_to_hash)

        try:
            # Determine password: use provided or generate temporary
            if password:
                if len(password) < 6:
                    flash("Password must be at least 6 characters long.", "error")
                    return redirect(url_for("add_student"))
                password_to_hash = password
                must_change = 0
                temp_password_display = None
            else:
                # Generate temporary password
                password_to_hash = generate_temporary_password()
                must_change = 1
                temp_password_display = password_to_hash

            password_hash = hash_password(password_to_hash)

            with get_db() as conn:
                conn.execute(
                    """INSERT INTO students
                       (student_id, name, roll_number,
                        department, semester, email, phone, password_hash, must_change_password)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        student_id,
                        name,
                        roll_number,
                        department,
                        semester,
                        email,
                        phone or None,
                        password_hash,
                        must_change
                    )
                )

            if temp_password_display:
                flash(f"Student registered. Temporary password: {temp_password_display}", "success")
            else:
                flash("Student registered successfully.", "success")

            return redirect(url_for("students"))

        except Exception as err:
            print("Add student error:", err)
            flash(
                "Could not register student. Student ID, "
                "Roll Number and Email must be unique.",
                "error"
            )

            return redirect(url_for("add_student"))

    return render_template("add_student.html")


# ==========================================
# LIVE ATTENDANCE PAGE (ADMIN ACCESS ONLY)
# ==========================================

@app.route("/live-attendance")
@admin_required
def live_attendance():
    return render_template("live_attendance.html")


# ==========================================
# FACE ENROLLMENT PAGE (ADMIN ACCESS ONLY)
# ==========================================

@app.route("/face-enrollment")
@admin_required
def face_enrollment():

    with get_db() as conn:

        students = conn.execute(
            """SELECT student_id, name, roll_number
               FROM students
               ORDER BY name"""
        ).fetchall()

    return render_template(
        "face_enrollment.html",
        students=students
    )


# ==========================================
# FACE ENROLLMENT API (ADMIN ACCESS ONLY)
# ==========================================

@app.route("/api/enroll-face", methods=["POST"])
def enroll_face_api():

    if not session.get("logged_in") or session.get("role") != "admin":
        return jsonify({
            "success": False,
            "message": "Unauthorized. Administrator login required."
        }), 401

    try:

        data = request.get_json(silent=True)

        if not data:

            return jsonify({
                "success": False,
                "message": "No data received."
            }), 400

        student_id = data.get("student_id", "").strip()
        frames = data.get("frames", [])

        if not student_id:

            return jsonify({
                "success": False,
                "message": "Please select a student."
            }), 400

        if not isinstance(frames, list) or len(frames) != 5:

            return jsonify({
                "success": False,
                "message": "Exactly 5 face samples are required."
            }), 400

        with get_db() as conn:

            student = conn.execute(
                """SELECT student_id, face_embedding
                   FROM students
                   WHERE student_id = ?""",
                (student_id,)
            ).fetchone()

        if student is None:

            return jsonify({
                "success": False,
                "message": "Student not found."
            }), 404

        if student["face_embedding"] is not None:

            return jsonify({
                "success": False,
                "message": "A face is already registered for this student."
            }), 409

        load_ai_models()

        embeddings = []

        for index, frame_data in enumerate(frames):

            if not isinstance(frame_data, str) or "," not in frame_data:

                return jsonify({
                    "success": False,
                    "message": f"Invalid image sample {index + 1}."
                }), 400

            image_data = frame_data.split(",", 1)[1]

            image_bytes = base64.b64decode(
                image_data,
                validate=True
            )

            image_array = np.frombuffer(
                image_bytes,
                dtype=np.uint8
            )

            frame = cv2.imdecode(
                image_array,
                cv2.IMREAD_COLOR
            )

            if frame is None:

                return jsonify({
                    "success": False,
                    "message": f"Could not read image sample {index + 1}."
                }), 400

            faces = face_detector.detect_faces(frame)

            if faces is None or len(faces) != 1:

                return jsonify({
                    "success": False,
                    "message": (
                        f"Sample {index + 1}: Please keep exactly "
                        "one face clearly visible."
                    )
                }), 400

            embedding = face_recognizer.get_embedding(
                frame,
                faces[0]
            )

            if embedding is None:

                return jsonify({
                    "success": False,
                    "message": f"Could not generate sample {index + 1}."
                }), 400

            embeddings.append(
                np.asarray(embedding, dtype=np.float32).flatten()
            )

        average_embedding = np.mean(
            embeddings,
            axis=0
        )

        norm = np.linalg.norm(average_embedding)

        if norm == 0:

            return jsonify({
                "success": False,
                "message": "Could not create a valid face embedding."
            }), 400

        average_embedding = average_embedding / norm

        embedding_bytes = average_embedding.astype(
            np.float32
        ).tobytes()

        with get_db() as conn:

            cursor = conn.execute(
                """UPDATE students
                   SET face_embedding = ?
                   WHERE student_id = ?
                   AND face_embedding IS NULL""",
                (embedding_bytes, student_id)
            )

            if cursor.rowcount != 1:

                return jsonify({
                    "success": False,
                    "message": "Face registration could not be completed."
                }), 409

        return jsonify({
            "success": True,
            "message": "Face registered successfully!"
        })

    except (ValueError, binascii.Error):

        return jsonify({
            "success": False,
            "message": "Invalid image data received."
        }), 400

    except Exception as error:

        print("Face enrollment error:", error)

        return jsonify({
            "success": False,
            "message": "An error occurred during face registration."
        }), 500


# ==========================================
# LIVE FACE ATTENDANCE API (ADMIN ACCESS ONLY)
# ==========================================

@app.route("/api/live-attendance", methods=["POST"])
def live_attendance_api():

    if not session.get("logged_in") or session.get("role") != "admin":
        return jsonify({
            "success": False,
            "message": "Unauthorized. Administrator login required."
        }), 401

    global match_streaks

    try:

        data = request.get_json(silent=True)

        if not data or not data.get("frame"):

            return jsonify({
                "success": False,
                "message": "No camera frame received."
            }), 400

        frame_data = data["frame"]

        if not isinstance(frame_data, str) or "," not in frame_data:

            return jsonify({
                "success": False,
                "message": "Invalid camera image."
            }), 400

        image_data = frame_data.split(",", 1)[1]

        image_bytes = base64.b64decode(
            image_data,
            validate=True
        )

        image_array = np.frombuffer(
            image_bytes,
            dtype=np.uint8
        )

        frame = cv2.imdecode(
            image_array,
            cv2.IMREAD_COLOR
        )

        if frame is None:

            return jsonify({
                "success": False,
                "message": "Could not read camera frame."
            }), 400

        system = load_live_system()

        faces = system.detector.detect_faces(frame)

        if faces is None or len(faces) == 0:

            match_streaks.clear()

            return jsonify({
                "success": True,
                "message": "No face detected. Look at the camera.",
                "status": "NO_FACE"
            })

        if len(faces) > 1:

            match_streaks.clear()

            return jsonify({
                "success": True,
                "message": (
                    "Multiple faces detected. "
                    "Keep only one face visible."
                ),
                "status": "MULTIPLE_FACES"
            })

        student, similarity = system.recognize_face(
            frame,
            faces[0]
        )

        if student is None:

            match_streaks.clear()

            return jsonify({
                "success": True,
                "message": "Unknown person.",
                "status": "UNKNOWN",
                "similarity": round(float(similarity), 3)
            })

        student_id = student["student_id"]

        match_streaks[student_id] = (
            match_streaks.get(student_id, 0) + 1
        )

        if match_streaks[student_id] < 3:

            return jsonify({
                "success": True,
                "message": "Face recognized. Verifying...",
                "status": "VERIFYING",
                "name": student["name"],
                "similarity": round(float(similarity), 3),
                "count": match_streaks[student_id]
            })

        attendance_message = system.process_attendance(
            student,
            similarity
        )

        if attendance_message == "Attendance Marked":

            status = "PRESENT"

        else:

            status = "ALREADY_MARKED"

        return jsonify({
            "success": True,
            "message": attendance_message,
            "status": status,
            "name": student["name"],
            "student_id": student_id,
            "similarity": round(float(similarity), 3)
        })

    except (ValueError, binascii.Error):

        return jsonify({
            "success": False,
            "message": "Invalid camera image data."
        }), 400

    except Exception as error:

        print("Live attendance error:", error)

        return jsonify({
            "success": False,
            "message": "An error occurred during live recognition."
        }), 500


# ==========================================
# ATTENDANCE RECORDS PAGE (ADMIN ACCESS ONLY)
# ==========================================

@app.route("/attendance-records")
@admin_required
def attendance_records():

    search = request.args.get("search", "").strip()
    selected_date = request.args.get("date", "").strip()

    query = """
        SELECT
            attendance.student_id,
            students.name,
            students.department,
            attendance.date,
            attendance.time,
            attendance.status
        FROM attendance
        JOIN students
            ON attendance.student_id = students.student_id
        WHERE 1=1
    """

    params = []

    # Search by student name or ID
    if search:
        query += """
            AND (
                students.name LIKE ?
                OR students.student_id LIKE ?
            )
        """
        params.extend([f"%{search}%", f"%{search}%"])

    # Filter by date
    if selected_date:
        query += " AND attendance.date = ?"
        params.append(selected_date)

    query += """
        ORDER BY attendance.date DESC, attendance.time DESC
    """

    with get_db() as conn:
        records = conn.execute(query, params).fetchall()

    return render_template(
        "attendance_records.html",
        records=records,
        search=search,
        selected_date=selected_date
    )


# ==========================================
# RUN FLASK APPLICATION
# ==========================================

# ==========================================
# REPORTS AND ANALYTICS (ADMIN ACCESS ONLY)
# ==========================================

@app.route("/reports")
@admin_required
def reports():
    from datetime import date, timedelta

    today = date.today()
    today_text = today.isoformat()
    last_week = (today - timedelta(days=6)).isoformat()

    with get_db() as conn:
        total_students = conn.execute(
            "SELECT COUNT(*) FROM students"
        ).fetchone()[0]

        total_records = conn.execute(
            "SELECT COUNT(*) FROM attendance"
        ).fetchone()[0]

        present_today = conn.execute(
            """SELECT COUNT(*) FROM attendance
               WHERE date = ? AND status = 'PRESENT'""",
            (today_text,)
        ).fetchone()[0]

        attendance_data = conn.execute(
            """SELECT date, COUNT(*) AS total
               FROM attendance
               WHERE date BETWEEN ? AND ? AND status = 'PRESENT'
               GROUP BY date
               ORDER BY date""",
            (last_week, today_text)
        ).fetchall()

    attendance_percentage = (
        round((present_today / total_students) * 100, 1)
        if total_students > 0 else 0
    )

    return render_template(
        "reports.html",
        total_students=total_students,
        total_records=total_records,
        present_today=present_today,
        attendance_percentage=attendance_percentage,
        attendance_data=attendance_data
    )


if __name__ == "__main__":

    app.run(debug=True)