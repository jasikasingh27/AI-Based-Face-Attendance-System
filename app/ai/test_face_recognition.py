
import cv2

from app.ai.face_detector import FaceDetector
from app.ai.face_recognizer import FaceRecognizer


def main():
    # Load both AI models
    detector = FaceDetector()
    recognizer = FaceRecognizer()

    # Start webcam
    camera = cv2.VideoCapture(0)

    if not camera.isOpened():
        print("Error: Could not open webcam.")
        return

    print("Face recognition test started.")
    print("Press Q to close the webcam.")

    embedding_generated = False

    while True:
        success, frame = camera.read()

        if not success:
            print("Could not read webcam frame.")
            break

        faces = detector.detect_faces(frame)

        if faces is not None and len(faces) > 0:
            frame = detector.draw_faces(frame, faces)

            # Generate embedding when exactly one face is visible
            if len(faces) == 1:
                embedding = recognizer.get_embedding(
                    frame, faces[0]
                )

                cv2.putText(
                    frame,
                    "Face Embedding Generated",
                    (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2
                )

                if not embedding_generated:
                    print("Face embedding generated successfully!")
                    print("Embedding shape:", embedding.shape)
                    embedding_generated = True

            else:
                cv2.putText(
                    frame,
                    "Only one person should be visible",
                    (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 0, 255),
                    2
                )

        cv2.imshow("YuNet + SFace Face Recognition", frame)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    camera.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
