import cv2
import numpy as np

# Standard ArcFace 112x112 5-point reference landmarks
ARCFACE_DST = np.array(
    [
        [38.2946, 51.6963],
        [73.5318, 51.5014],
        [56.0252, 71.7366],
        [41.5493, 92.3655],
        [70.7299, 92.2041],
    ],
    dtype=np.float32,
)


def align_face(
    image_bgr: np.ndarray,
    landmarks: np.ndarray,
    output_size: tuple[int, int] = (112, 112),
) -> np.ndarray:
    """Align a detected face using 5-point similarity transform."""
    src = np.asarray(landmarks, dtype=np.float32).reshape(5, 2)
    dst = ARCFACE_DST.copy()
    if output_size != (112, 112):
        dst[:, 0] *= output_size[0] / 112.0
        dst[:, 1] *= output_size[1] / 112.0

    matrix, _ = cv2.estimateAffinePartial2D(src, dst, method=cv2.LMEDS)
    if matrix is None:
        return cv2.resize(image_bgr, output_size, interpolation=cv2.INTER_LINEAR)

    return cv2.warpAffine(
        image_bgr,
        matrix,
        output_size,
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )
