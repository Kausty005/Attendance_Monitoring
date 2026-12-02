from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
import onnxruntime as ort

from app.core.config import get_settings
from app.vision.face_aligner import align_face


def _create_ort_session(model_path: Path) -> ort.InferenceSession:
    opts = ort.SessionOptions()
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    opts.intra_op_num_threads = 4
    opts.inter_op_num_threads = 1
    opts.enable_mem_pattern = True
    opts.enable_cpu_mem_arena = False

    available = ort.get_available_providers()
    providers = (
        ["CUDAExecutionProvider", "CPUExecutionProvider"]
        if "CUDAExecutionProvider" in available
        else ["CPUExecutionProvider"]
    )
    return ort.InferenceSession(str(model_path), sess_options=opts, providers=providers)


@dataclass
class OnnxFaceObject:
    bbox: np.ndarray
    det_score: float
    kps: np.ndarray
    normed_embedding: Optional[np.ndarray] = None


class OnnxArcFaceModel:
    def __init__(self, model_path: Path) -> None:
        self.session = _create_ort_session(model_path)
        self.input_name = self.session.get_inputs()[0].name

    def get_feat(self, aligned_bgr: np.ndarray, tta_flip: bool = False) -> np.ndarray:
        img = cv2.resize(aligned_bgr, (112, 112), interpolation=cv2.INTER_LINEAR)
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB).astype(np.float32)
        blob = np.transpose((rgb - 127.5) / 127.5, (2, 0, 1))[None, ...]
        vec = np.asarray(
            self.session.run(None, {self.input_name: blob})[0][0],
            dtype=np.float32,
        )

        if tta_flip:
            flipped = cv2.flip(rgb, 1)
            blob_flip = np.transpose((flipped - 127.5) / 127.5, (2, 0, 1))[None, ...]
            vec_flip = np.asarray(
                self.session.run(None, {self.input_name: blob_flip})[0][0],
                dtype=np.float32,
            )
            vec = (vec + vec_flip) * 0.5

        n = float(np.linalg.norm(vec))
        return vec / n if n > 0 else vec

    def get_feats_batch(self, aligned_list: List[np.ndarray]) -> List[np.ndarray]:
        return [self.get_feat(crop, tta_flip=False) for crop in aligned_list]


class OnnxSCRFDDetector:
    def __init__(self, model_path: Path, det_thresh: float = 0.45) -> None:
        self.session = _create_ort_session(model_path)
        self.input_name = self.session.get_inputs()[0].name
        self.det_thresh = det_thresh
        self._feat_strides = [8, 16, 32]
        self._num_anchors = 2
        self._center_cache: Dict[Tuple[int, int, int], np.ndarray] = {}

    def _get_anchor_centers(self, height: int, width: int, stride: int) -> np.ndarray:
        key = (height, width, stride)
        if key in self._center_cache:
            return self._center_cache[key]
        anchor_centers = np.stack(np.mgrid[:height, :width][::-1], axis=-1).astype(
            np.float32
        )
        anchor_centers = (anchor_centers * stride).reshape((-1, 2))
        anchor_centers = np.stack(
            [anchor_centers] * self._num_anchors, axis=1
        ).reshape((-1, 2))
        self._center_cache[key] = anchor_centers
        return anchor_centers

    def detect(
        self,
        image_bgr: np.ndarray,
        input_size: Tuple[int, int] = (640, 640),
        nms_thresh: float = 0.4,
        det_thresh_override: Optional[float] = None,
    ) -> Tuple[np.ndarray, np.ndarray]:
        thresh = det_thresh_override if det_thresh_override is not None else self.det_thresh
        h, w = image_bgr.shape[:2]
        im_ratio = float(h) / w
        model_ratio = float(input_size[1]) / input_size[0]
        if im_ratio > model_ratio:
            new_height = input_size[1]
            new_width = max(32, int(new_height / im_ratio))
        else:
            new_width = input_size[0]
            new_height = max(32, int(new_width * im_ratio))

        det_scale = float(new_height) / h
        resized = cv2.resize(image_bgr, (new_width, new_height))
        det_img = np.zeros((input_size[1], input_size[0], 3), dtype=np.uint8)
        det_img[:new_height, :new_width, :] = resized

        rgb = cv2.cvtColor(det_img, cv2.COLOR_BGR2RGB).astype(np.float32)
        blob = np.transpose((rgb - 127.5) / 128.0, (2, 0, 1))[None, ...]

        net_outs = self.session.run(None, {self.input_name: blob})
        fmc = len(self._feat_strides)

        scores_list = []
        bboxes_list = []
        kpss_list = []
        for idx, stride in enumerate(self._feat_strides):
            scores = net_outs[idx]
            bbox_preds = net_outs[idx + fmc] * stride
            kps_preds = net_outs[idx + fmc * 2] * stride

            fh = input_size[1] // stride
            fw = input_size[0] // stride
            centers = self._get_anchor_centers(fh, fw, stride)

            pos_inds = np.where(scores[:, 0] >= thresh)[0]
            if len(pos_inds) == 0:
                continue

            pos_scores = scores[pos_inds]
            pos_centers = centers[pos_inds]
            pos_bbox_d = bbox_preds[pos_inds]
            x1 = pos_centers[:, 0] - pos_bbox_d[:, 0]
            y1 = pos_centers[:, 1] - pos_bbox_d[:, 1]
            x2 = pos_centers[:, 0] + pos_bbox_d[:, 2]
            y2 = pos_centers[:, 1] + pos_bbox_d[:, 3]
            bboxes = np.stack([x1, y1, x2, y2], axis=-1)

            pos_kps_d = kps_preds[pos_inds].reshape((-1, 5, 2))
            kpss = pos_centers[:, None, :] + pos_kps_d

            scores_list.append(pos_scores)
            bboxes_list.append(bboxes)
            kpss_list.append(kpss)

        if not scores_list:
            return np.zeros((0, 5), dtype=np.float32), np.zeros((0, 5, 2), dtype=np.float32)

        scores = np.vstack(scores_list).ravel()
        bboxes = np.vstack(bboxes_list) / det_scale
        kpss = np.vstack(kpss_list) / det_scale

        # Clamp and filter invalid boxes
        bboxes[:, [0, 2]] = np.clip(bboxes[:, [0, 2]], 0, w)
        bboxes[:, [1, 3]] = np.clip(bboxes[:, [1, 3]], 0, h)
        bw = bboxes[:, 2] - bboxes[:, 0]
        bh = bboxes[:, 3] - bboxes[:, 1]
        aspect = bw / np.maximum(bh, 1.0)
        valid = (bw >= 12) & (bh >= 12) & (aspect >= 0.35) & (aspect <= 2.2)

        bboxes = bboxes[valid]
        scores = scores[valid]
        kpss = kpss[valid]
        if len(scores) == 0:
            return np.zeros((0, 5), dtype=np.float32), np.zeros((0, 5, 2), dtype=np.float32)

        order = scores.argsort()[::-1]
        bboxes = bboxes[order]
        scores = scores[order]
        kpss = kpss[order]

        keep = self._nms(bboxes, scores, nms_thresh)
        det_out = np.hstack([bboxes[keep], scores[keep, None]]).astype(np.float32)
        return det_out, kpss[keep].astype(np.float32)

    @staticmethod
    def _nms(dets: np.ndarray, scores: np.ndarray, thresh: float) -> List[int]:
        x1, y1, x2, y2 = dets[:, 0], dets[:, 1], dets[:, 2], dets[:, 3]
        areas = (x2 - x1 + 1) * (y2 - y1 + 1)
        order = np.arange(len(scores))
        keep: List[int] = []
        while order.size > 0:
            i = int(order[0])
            keep.append(i)
            xx1 = np.maximum(x1[i], x1[order[1:]])
            yy1 = np.maximum(y1[i], y1[order[1:]])
            xx2 = np.minimum(x2[i], x2[order[1:]])
            yy2 = np.minimum(y2[i], y2[order[1:]])
            w = np.maximum(0.0, xx2 - xx1 + 1)
            h = np.maximum(0.0, yy2 - yy1 + 1)
            inter = w * h
            ovr = inter / (areas[i] + areas[order[1:]] - inter + 1e-6)
            inds = np.where(ovr <= thresh)[0]
            order = order[inds + 1]
        return keep


class OnnxFaceAnalysis:
    """Drop-in pure-ONNX replacement for insightface.app.FaceAnalysis with batched ArcFace."""

    def __init__(self, model_dir: Path, det_thresh: float = 0.45) -> None:
        det_path = model_dir / "det_10g.onnx"
        rec_path = model_dir / "w600k_r50.onnx"
        if not det_path.exists() or not rec_path.exists():
            raise FileNotFoundError(
                f"ONNX models missing in {model_dir}. Expected det_10g.onnx and w600k_r50.onnx."
            )
        self.detector = OnnxSCRFDDetector(det_path, det_thresh=det_thresh)
        self.recognizer = OnnxArcFaceModel(rec_path)
        self.models = {"recognition": self.recognizer}
        self.det_size = (640, 640)

    def prepare(
        self,
        ctx_id: int = 0,
        det_size: Tuple[int, int] = (640, 640),
        det_thresh: float = 0.45,
    ) -> None:
        self.det_size = det_size
        self.detector.det_thresh = det_thresh

    def detect_only(
        self,
        image_bgr: np.ndarray,
        det_size: Optional[Tuple[int, int]] = None,
        det_thresh: Optional[float] = None,
    ) -> List[OnnxFaceObject]:
        size = det_size or self.det_size
        det_out, kpss = self.detector.detect(
            image_bgr, input_size=size, det_thresh_override=det_thresh
        )
        return [
            OnnxFaceObject(
                bbox=det_out[idx, :4],
                det_score=float(det_out[idx, 4]),
                kps=kpss[idx],
                normed_embedding=None,
            )
            for idx in range(len(det_out))
        ]

    def populate_embeddings(
        self,
        image_bgr: np.ndarray,
        faces: List[OnnxFaceObject],
        tta_flip: bool = False,
    ) -> List[OnnxFaceObject]:
        if not faces:
            return faces
        aligned = [align_face(image_bgr, f.kps, (112, 112)) for f in faces]
        if tta_flip:
            for f, crop in zip(faces, aligned):
                f.normed_embedding = self.recognizer.get_feat(crop, tta_flip=True)
        else:
            embs = self.recognizer.get_feats_batch(aligned)
            for f, emb in zip(faces, embs):
                f.normed_embedding = emb
        return faces

    def get(self, image_bgr: np.ndarray) -> List[OnnxFaceObject]:
        faces = self.detect_only(image_bgr)
        return self.populate_embeddings(image_bgr, faces)


def resolve_onnx_model_dir() -> Path:
    settings = get_settings()
    candidates = [
        settings.STORAGE_ROOT / "models" / settings.INSIGHTFACE_MODEL_PACK,
        Path.home() / ".insightface" / "models" / settings.INSIGHTFACE_MODEL_PACK,
    ]
    for c in candidates:
        if (c / "det_10g.onnx").exists() and (c / "w600k_r50.onnx").exists():
            return c

    # Auto-download buffalo_l ONNX weights on first run if absent
    target = candidates[0]
    if settings.INSIGHTFACE_MODEL_PACK == "buffalo_l":
        import urllib.request
        import zipfile

        target.mkdir(parents=True, exist_ok=True)
        zip_path = target / "buffalo_l.zip"
        urllib.request.urlretrieve(
            "https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_l.zip",
            zip_path,
        )
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(target)
        zip_path.unlink(missing_ok=True)
    return target
