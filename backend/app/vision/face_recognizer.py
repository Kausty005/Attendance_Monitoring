from typing import Optional

import numpy as np

from app.core.config import get_settings
from app.vision.face_aligner import align_face
from app.vision.face_detector import DetectedFace, get_insightface_app


class FaceRecognizer:
    """Stage 5: ArcFace embedding extraction on aligned 112x112 face crops."""

    def __init__(self) -> None:
        self.model_version = get_settings().INSIGHTFACE_MODEL_PACK

    def extract_embedding(
        self,
        frame_bgr: np.ndarray,
        face: DetectedFace,
    ) -> Optional[np.ndarray]:
        if face.embedding is not None:
            vec = face.embedding.astype(np.float32)
            norm = float(np.linalg.norm(vec))
            return vec / norm if norm > 0 else vec

        if face.landmarks is None:
            return None

        aligned = align_face(frame_bgr, face.landmarks, (112, 112))
        app = get_insightface_app()
        rec_model = app.models.get("recognition")
        if rec_model is None:
            return None

        feat = rec_model.get_feat(aligned)
        vec = np.asarray(feat, dtype=np.float32).reshape(-1)
        norm = float(np.linalg.norm(vec))
        return vec / norm if norm > 0 else vec
