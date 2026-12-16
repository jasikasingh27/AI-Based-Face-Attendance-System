
import cv2
from pathlib import Path


class FaceDetector:
    def __init__(self):
        # Locate the YuNet model
        project_root = Path(__file__).resolve().parents[2]

        model_path = (
            project_root
            / "models"
            / "face_detection_yunet_2023mar.onnx"
        )

        if not model_path.exists():
            raise FileNotFoundError(
                f"YuNet model not found: {model_path}"
            )

        # Load YuNet face detection model
        self.detector = cv2.FaceDetectorYN_create(
            str(model_path),
            "",
            (320, 320),
            0.8,
            0.3,
            5000
        )

    def detect_faces(self, frame):
        height, width = frame.shape[:2]

        # Update input size according to webcam frame
        self.detector.setInputSize((width, height))

        # Detect faces
        _, faces = self.detector.detect(frame)

        return faces

    def draw_faces(self, frame, faces):
        if faces is None:
            return frame

        for face in faces:
            x, y, width, height = face[:4].astype(int)

            # Draw rectangle around detected face
            cv2.rectangle(
                frame,
                (x, y),
                (x + width, y + height),
                (0, 255, 0),
                2
            )

            cv2.putText(
                frame,
                "Face Detected",
                (x, max(y - 10, 20)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 0),
                2
            )

        return frame


def main():
    detector = FaceDetector()

    # Open laptop webcam
    camera = cv2.VideoCapture(0)

    if not camera.isOpened():
        print("Error: Could not open webcam.")
        return

    print("Face detection started.")
    print("Press Q to close the webcam.")

    while True:
        success, frame = camera.read()

        if not success:
            print("Could not read webcam frame.")
            break

        faces = detector.detect_faces(frame)
        frame = detector.draw_faces(frame, faces)

        cv2.imshow("AI Face Detection - YuNet", frame)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    camera.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
