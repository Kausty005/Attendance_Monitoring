import cv2
import numpy as np


def assess_face_quality(
    face_crop_bgr: np.ndarray,
    det_score: float,
    landmarks: np.ndarray | None = None,
) -> float:
    """
    Compute a calibrated [0, 1] face quality score combining:
    - Detection confidence
    - Face crop resolution
    - Laplacian sharpness
    - Brightness suitability
    - Landmark horizontal symmetry (proxy for frontal pose)
    """
    if face_crop_bgr is None or face_crop_bgr.size == 0:
        return 0.0

    h, w = face_crop_bgr.shape[:2]
    min_dim = min(h, w)
    size_score = min(1.0, max(0.1, (min_dim - 20) / 92.0))

    gray = cv2.cvtColor(face_crop_bgr, cv2.COLOR_BGR2GRAY)
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    sharp_score = min(1.0, lap_var / 180.0)

    mean_bright = float(np.mean(gray))
    bright_score = max(0.0, 1.0 - abs(mean_bright - 128.0) / 128.0)

    pose_score = 1.0
    if landmarks is not None and landmarks.shape == (5, 2):
        left_eye, right_eye, nose = landmarks[0], landmarks[1], landmarks[2]
        eye_dist = float(np.linalg.norm(right_eye - left_eye))
        if eye_dist > 1.0:
            nose_to_left = abs(float(nose[0] - left_eye[0]))
            nose_to_right = abs(float(right_eye[0] - nose[0]))
            symmetry = min(nose_to_left, nose_to_right) / max(
                nose_to_left, nose_to_right, 1e-5
            )
            pose_score = max(0.2, min(1.0, symmetry * 1.25))

    quality = (
        0.30 * float(det_score)
        + 0.25 * size_score
        + 0.20 * sharp_score
        + 0.15 * pose_score
        + 0.10 * bright_score
    )
    return round(max(0.0, min(1.0, quality)), 4)
