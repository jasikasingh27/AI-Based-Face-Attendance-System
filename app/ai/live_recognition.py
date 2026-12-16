
import cv2
import numpy as np

from app.ai.face_detector import FaceDetector
from app.ai.face_recognizer import FaceRecognizer
from app.database.db import get_db
from app.services.attendance_service import mark_attendance


MATCH_THRESHOLD = 0.40


class LiveFaceRecognition:

    def __init__(self):
        print("Loading face recognition models...")

        self.detector = FaceDetector()
        self.recognizer = FaceRecognizer()

        self.known_students = []

        # Store attendance results during this webcam session
        self.attendance_status = {}

        self.load_registered_students()

    # ----------------------------------
    # LOAD REGISTERED STUDENTS
    # ----------------------------------

    def load_registered_students(self):

        with get_db() as conn:

            students = conn.execute(
                """
                SELECT student_id, name, face_embedding
                FROM students
                WHERE face_embedding IS NOT NULL
                """
            ).fetchall()

        self.known_students = []

        for student in students:

            embedding = np.frombuffer(
                student["face_embedding"],
                dtype=np.float32
            )

            if embedding.shape != (128,):
                print(
                    f"Skipping invalid embedding: "
                    f"{student['student_id']}"
                )
                continue

            self.known_students.append({
                "student_id": student["student_id"],
                "name": student["name"],
                "embedding": embedding
            })

        print(
            f"Loaded {len(self.known_students)} "
            "registered face embeddings."
        )

    # ----------------------------------
    # RECOGNIZE FACE
    # ----------------------------------

    def recognize_face(self, frame, face):

        if not self.known_students:
            return None, 0.0

        live_embedding = self.recognizer.get_embedding(
            frame,
            face
        )

        best_student = None
        best_similarity = -1.0

        for student in self.known_students:

            similarity = self.recognizer.compare_faces(
                live_embedding,
                student["embedding"]
            )

            if similarity > best_similarity:
                best_similarity = similarity
                best_student = student

        if best_similarity >= MATCH_THRESHOLD:
            return best_student, best_similarity

        return None, best_similarity

    # ----------------------------------
    # MARK ATTENDANCE
    # ----------------------------------

    def process_attendance(self, student, similarity):

        student_id = student["student_id"]

        # Do not repeatedly process the same student
        if student_id in self.attendance_status:
            return self.attendance_status[student_id]

        success, message = mark_attendance(
            student_id,
            similarity
        )

        if success:
            status = "Attendance Marked"
        else:
            status = message

        self.attendance_status[student_id] = status

        print(message)

        return status

    # ----------------------------------
    # START WEBCAM
    # ----------------------------------

    def start(self):

        if not self.known_students:
            print("No registered face embeddings found.")
            return

        camera = cv2.VideoCapture(0)

        if not camera.isOpened():
            print("Error: Could not open webcam.")
            return

        print("Live face attendance started.")
        print("Press Q to close the webcam.")

        try:

            while True:

                success, frame = camera.read()

                if not success:
                    print("Could not read webcam frame.")
                    break

                faces = self.detector.detect_faces(frame)

                if faces is not None:

                    for face in faces:

                        x, y, width, height = (
                            face[:4].astype(int)
                        )

                        student, similarity = (
                            self.recognize_face(frame, face)
                        )

                        if student is not None:

                            status = self.process_attendance(
                                student,
                                similarity
                            )

                            label = (
                                f"{student['name']} - {status}"
                            )

                            color = (0, 255, 0)

                        else:

                            label = "Unknown Person"
                            color = (0, 0, 255)

                        cv2.rectangle(
                            frame,
                            (x, y),
                            (x + width, y + height),
                            color,
                            2
                        )

                        cv2.putText(
                            frame,
                            label,
                            (x, max(y - 10, 25)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.55,
                            color,
                            2
                        )

                cv2.imshow(
                    "AI Face Attendance System",
                    frame
                )

                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

        finally:

            camera.release()
            cv2.destroyAllWindows()


# ----------------------------------
# MAIN FUNCTION
# ----------------------------------

if __name__ == "__main__":

    system = LiveFaceRecognition()
    system.start()
