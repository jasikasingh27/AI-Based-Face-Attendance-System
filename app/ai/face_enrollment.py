
import cv2
import numpy as np

from app.ai.face_detector import FaceDetector
from app.ai.face_recognizer import FaceRecognizer


def capture_face_embedding():
    detector = FaceDetector()
    recognizer = FaceRecognizer()

    camera = cv2.VideoCapture(0)

    if not camera.isOpened():
        raise RuntimeError("Could not open webcam.")

    embeddings = []

    try:
        while len(embeddings) < 5:
            success, frame = camera.read()

            if not success:
                raise RuntimeError("Could not read webcam frame.")

            faces = detector.detect_faces(frame)

            if faces is not None and len(faces) == 1:
                embedding = recognizer.get_embedding(
                    frame, faces[0]
                )
                embeddings.append(embedding)

                message = (
                    f"Face samples: {len(embeddings)}/5"
                )
                color = (0, 255, 0)

            elif faces is not None and len(faces) > 1:
                message = "Only one person should be visible"
                color = (0, 0, 255)

            else:
                message = "Please look at the camera"
                color = (0, 255, 255)

            frame = detector.draw_faces(frame, faces)

            cv2.putText(
                frame,
                message,
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                color,
                2
            )

            cv2.imshow("Student Face Enrollment", frame)

            key = cv2.waitKey(1) & 0xFF

            if key == ord("q") or key == 27:
                return None

        # Average the five face embeddings
        final_embedding = np.mean(embeddings, axis=0)

        # Normalize the final embedding
        norm = np.linalg.norm(final_embedding)

        if norm == 0:
            raise RuntimeError("Invalid face embedding.")

        final_embedding = final_embedding / norm

        # Convert embedding into bytes for SQLite
        return final_embedding.astype(np.float32).tobytes()

    finally:
        camera.release()
        cv2.destroyAllWindows()
