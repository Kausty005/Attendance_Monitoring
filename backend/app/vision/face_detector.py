from dataclasses import dataclass
from functools import lru_cache
from typing import List, Optional

import numpy as np

from app.core.config import get_settings
from app.core.logging import get_logger
from app.vision.face_quality import assess_face_quality

logger = get_logger(__name__)


@dataclass
class DetectedFace:
    bbox: tuple[float, float, float, float]  # pixel x1, y1, x2, y2
    bbox_norm: tuple[float, float, float, float]  # normalized 0..1
    landmarks: Optional[np.ndarray]  # (5, 2)
    det_score: float
    quality_score: float
    embedding: Optional[np.ndarray]  # 512-d normalized ArcFace vector
    crop_bgr: np.ndarray


@lru_cache(maxsize=1)
def get_insightface_app():
    """Load SCRFD + ArcFace once per worker process (InsightFace or pure ONNX Runtime)."""
    settings = get_settings()
    try:
        from insightface.app import FaceAnalysis  # type: ignore

        logger.info(
            "Loading InsightFace model pack '%s'...",
            settings.INSIGHTFACE_MODEL_PACK,
        )
        app = FaceAnalysis(
            name=settings.INSIGHTFACE_MODEL_PACK,
            providers=["CUDAExecutionProvider", "CPUExecutionProvider"],
        )
        app.prepare(
            ctx_id=0, det_size=(640, 640), det_thresh=settings.DETECTION_THRESHOLD
        )
        return app
    except ImportError:
        from app.vision.onnx_insightface import OnnxFaceAnalysis, resolve_onnx_model_dir

        model_dir = resolve_onnx_model_dir()
        logger.info(
            "Using ONNX Runtime SCRFD + ArcFace from %s",
            model_dir,
        )
        app = OnnxFaceAnalysis(
            model_dir=model_dir, det_thresh=settings.DETECTION_THRESHOLD
        )
        app.prepare(
            ctx_id=0, det_size=(640, 640), det_thresh=settings.DETECTION_THRESHOLD
        )
        return app


class FaceDetector:
    """Stage 4: Multi-scale SCRFD face detection + landmark extraction."""

    def __init__(self) -> None:
        settings = get_settings()
        self.det_threshold = settings.DETECTION_THRESHOLD

    def detect_faces(
        self,
        image_bgr: np.ndarray,
        enable_tiling: bool = True,
        det_thresh_override: Optional[float] = None,
        tta_flip: bool = False,
    ) -> List[DetectedFace]:
        if image_bgr is None or image_bgr.size == 0:
            return []

        app = get_insightface_app()
        h, w = image_bgr.shape[:2]
        thresh = (
            det_thresh_override
            if det_thresh_override is not None
            else self.det_threshold
        )

        # Use 640x640 (native SCRFD exported shape, low RAM & fast); tile high-res frames
        det_size = (640, 640)
        if hasattr(app, "detect_only"):
            raw_faces = list(
                app.detect_only(image_bgr, det_size=det_size, det_thresh=thresh)
            )
            if enable_tiling and max(h, w) >= 1600:
                tile_detections = self._detect_tiled(app, image_bgr, thresh)
                raw_faces = self._nms_insight_faces(
                    raw_faces + tile_detections, iou_thresh=0.45
                )
            # Compute ArcFace embeddings ONLY ONCE per deduplicated face AFTER NMS
            app.populate_embeddings(image_bgr, raw_faces, tta_flip=tta_flip)
        else:
            raw_faces = list(app.get(image_bgr))
            if enable_tiling and max(h, w) >= 1600:
                tile_detections = self._detect_tiled(app, image_bgr, thresh)
                raw_faces = self._nms_insight_faces(
                    raw_faces + tile_detections, iou_thresh=0.45
                )

        results: List[DetectedFace] = []
        for f in raw_faces:
            score = float(getattr(f, "det_score", 0.0))
            if score < thresh:
                continue
            x1, y1, x2, y2 = [float(v) for v in f.bbox]
            ix1 = max(0, int(round(x1)))
            iy1 = max(0, int(round(y1)))
            ix2 = min(w, int(round(x2)))
            iy2 = min(h, int(round(y2)))
            if ix2 - ix1 < 14 or iy2 - iy1 < 14:
                continue

            crop = image_bgr[iy1:iy2, ix1:ix2].copy()
            kps = getattr(f, "kps", None)
            landmarks = np.asarray(kps, dtype=np.float32) if kps is not None else None
            quality = assess_face_quality(crop, score, landmarks)

            emb = getattr(f, "normed_embedding", None)
            if emb is None and getattr(f, "embedding", None) is not None:
                raw_emb = np.asarray(f.embedding, dtype=np.float32)
                norm = np.linalg.norm(raw_emb)
                emb = raw_emb / norm if norm > 0 else raw_emb
            elif emb is not None:
                emb = np.asarray(emb, dtype=np.float32)

            results.append(
                DetectedFace(
                    bbox=(x1, y1, x2, y2),
                    bbox_norm=(
                        round(x1 / w, 4),
                        round(y1 / h, 4),
                        round(x2 / w, 4),
                        round(y2 / h, 4),
                    ),
                    landmarks=landmarks,
                    det_score=round(score, 4),
                    quality_score=quality,
                    embedding=emb,
                    crop_bgr=crop,
                )
            )
        return results

    def _detect_tiled(
        self, app, image_bgr: np.ndarray, thresh: float
    ) -> list:
        h, w = image_bgr.shape[:2]
        mid_x, mid_y = w // 2, h // 2
        pad_x, pad_y = int(w * 0.08), int(h * 0.08)

        tiles = [
            (0, 0, min(w, mid_x + pad_x), min(h, mid_y + pad_y)),
            (max(0, mid_x - pad_x), 0, w, min(h, mid_y + pad_y)),
            (0, max(0, mid_y - pad_y), min(w, mid_x + pad_x), h),
            (max(0, mid_x - pad_x), max(0, mid_y - pad_y), w, h),
        ]

        collected = []
        for tx1, ty1, tx2, ty2 in tiles:
            tile = image_bgr[ty1:ty2, tx1:tx2]
            dets = (
                app.detect_only(tile, det_size=(640, 640), det_thresh=thresh)
                if hasattr(app, "detect_only")
                else app.get(tile)
            )
            for f in dets:
                f.bbox = np.array(
                    [
                        f.bbox[0] + tx1,
                        f.bbox[1] + ty1,
                        f.bbox[2] + tx1,
                        f.bbox[3] + ty1,
                    ],
                    dtype=np.float32,
                )
                if getattr(f, "kps", None) is not None:
                    f.kps = f.kps + np.array([tx1, ty1], dtype=np.float32)
                collected.append(f)
        return collected

    @staticmethod
    def _nms_insight_faces(faces: list, iou_thresh: float = 0.45) -> list:
        if not faces:
            return []
        ordered = sorted(
            faces, key=lambda x: float(getattr(x, "det_score", 0.0)), reverse=True
        )
        kept = []
        for cand in ordered:
            cb = cand.bbox
            duplicate = False
            for k in kept:
                kb = k.bbox
                ix1 = max(cb[0], kb[0])
                iy1 = max(cb[1], kb[1])
                ix2 = min(cb[2], kb[2])
                iy2 = min(cb[3], kb[3])
                inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
                area_c = max(1.0, (cb[2] - cb[0]) * (cb[3] - cb[1]))
                area_k = max(1.0, (kb[2] - kb[0]) * (kb[3] - kb[1]))
                iou = inter / (area_c + area_k - inter + 1e-6)
                if iou > iou_thresh:
                    duplicate = True
                    break
            if not duplicate:
                kept.append(cand)
        return kept
