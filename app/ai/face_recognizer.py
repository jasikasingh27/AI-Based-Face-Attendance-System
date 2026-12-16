
import cv2
import numpy as np
from pathlib import Path


class FaceRecognizer:
    def __init__(self):
        # Find the project root directory
        project_root = Path(__file__).resolve().parents[2]

        model_path = (
            project_root
            / "models"
            / "face_recognition_sface_2021dec.onnx"
        )

        if not model_path.exists():
            raise FileNotFoundError(
                f"SFace model not found: {model_path}"
            )

        # Load SFace recognition model
        self.recognizer = cv2.FaceRecognizerSF_create(
            str(model_path),
            ""
        )

    def get_embedding(self, frame, face):
        """
        Generate a numerical face embedding.

        frame: Original webcam image.
        face: Face detection result from YuNet.
        """

        # Align and crop the detected face
        aligned_face = self.recognizer.alignCrop(
            frame,
            face
        )

        # Generate face embedding
        embedding = self.recognizer.feature(
            aligned_face
        )

        # Return a normalized 128-dimensional vector
        embedding = embedding.astype(np.float32)

        return embedding.flatten()

    def compare_faces(self, embedding1, embedding2):
        """
        Compare two face embeddings using cosine similarity.
        """

        embedding1 = np.asarray(
            embedding1, dtype=np.float32
        ).reshape(1, -1)

        embedding2 = np.asarray(
            embedding2, dtype=np.float32
        ).reshape(1, -1)

        similarity = self.recognizer.match(
            embedding1,
            embedding2,
            cv2.FaceRecognizerSF_FR_COSINE
        )

        return float(similarity)


if __name__ == "__main__":
    print("SFace recognizer module loaded successfully.")

