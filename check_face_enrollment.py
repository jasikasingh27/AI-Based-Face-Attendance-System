from app.database.db import get_db

with get_db() as conn:
    students = conn.execute(
        """
        SELECT student_id, name, face_embedding
        FROM students
        """
    ).fetchall()

    for student in students:
        if student["face_embedding"]:
            print(student["student_id"], student["name"], "Face Registered")
            print("Embedding size:", len(student["face_embedding"]))
        else:
            print(student["student_id"], student["name"], "Face Not Registered")