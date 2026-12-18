from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np

from app.core.config import get_settings
from app.vision.face_detector import DetectedFace, FaceDetector
from app.vision.face_recognizer import FaceRecognizer
from app.vision.liveness_detector import (
    LivenessDetector,
    LivenessFrameSample,
    LivenessResult,
)


@dataclass
class ProbeObservation:
    """Extracted face observation from a single live mobile camera frame."""

    frame_bgr: np.ndarray
    face: DetectedFace
    embedding: np.ndarray


@dataclass
class Verification1To1Result:
    """Complete outcome of a 1:1 biometric verification + liveness check."""

    decision: str  # 'VERIFIED' | 'REJECTED_MISMATCH' | 'REJECTED_SPOOF' | 'REJECTED_QUALITY'
    verified: bool
    match_score: float
    max_template_score: float
    mean_template_score: float
    threshold_used: float
    target_fpr: float
    liveness_passed: bool
    liveness_score: float
    liveness_details: Dict[str, Any] = field(default_factory=dict)
    face_quality_score: float = 0.0
    frames_analyzed: int = 0
    valid_face_frames: int = 0
    rejection_reason: Optional[str] = None


class Verifier1To1:
    """
    Production-grade 1:1 Biometric Face Verification Engine.

    Key anti-proxy & accuracy controls:
    1. Strictly 1:1 comparison: compares probe frames ONLY against the claimed
       student's enrolled encrypted ArcFace embeddings (no 1:N search).
    2. Single-face enforcement: rejects frames containing >1 face to prevent
       co-presence / proxy substitution attacks.
    3. Quality & resolution gating: requires >= MIN_VERIFICATION_FRAMES clear,
       well-lit, high-confidence close-up faces (>= MIN_FACE_SIZE_1TO1 px).
    4. Multi-frame quality-weighted embedding fusion + TTA-flipped ArcFace extraction.
    5. Hybrid passive + active liveness verification before accepting identity.
    6. Calibrated high-security threshold (default 0.45) targeting FPR < 0.5%.
    """

    def __init__(
        self,
        threshold: Optional[float] = None,
        liveness_min_score: Optional[float] = None,
        min_frames: Optional[int] = None,
    ) -> None:
        settings = get_settings()
        self.threshold = (
            threshold if threshold is not None else settings.VERIFICATION_1TO1_THRESHOLD
        )
        self.target_fpr = settings.TARGET_FPR
        self.min_frames = (
            min_frames if min_frames is not None else settings.MIN_VERIFICATION_FRAMES
        )
        self.min_face_size = settings.MIN_FACE_SIZE_1TO1
        self.min_quality = settings.MIN_FACE_QUALITY_1TO1
        self.enforce_single_face = settings.ENFORCE_SINGLE_FACE_1TO1
        self.liveness_detector = LivenessDetector(min_score=liveness_min_score)

    @staticmethod
    def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
        va = np.asarray(a, dtype=np.float32).reshape(-1)
        vb = np.asarray(b, dtype=np.float32).reshape(-1)
        na = float(np.linalg.norm(va))
        nb = float(np.linalg.norm(vb))
        if na == 0.0 or nb == 0.0:
            return 0.0
        return float(np.dot(va / na, vb / nb))

    def verify_frames(
        self,
        frames_bgr: List[np.ndarray],
        enrolled_embeddings: List[np.ndarray],
        challenge_type: str = "passive",
        mirrored: bool = True,
        detector: Optional[FaceDetector] = None,
        recognizer: Optional[FaceRecognizer] = None,
    ) -> Verification1To1Result:
        if not enrolled_embeddings:
            return Verification1To1Result(
                decision="REJECTED_QUALITY",
                verified=False,
                match_score=0.0,
                max_template_score=0.0,
                mean_template_score=0.0,
                threshold_used=self.threshold,
                target_fpr=self.target_fpr,
                liveness_passed=False,
                liveness_score=0.0,
                frames_analyzed=len(frames_bgr),
                rejection_reason="Student has no enrolled biometric reference templates.",
            )

        if len(frames_bgr) < self.min_frames:
            return Verification1To1Result(
                decision="REJECTED_QUALITY",
                verified=False,
                match_score=0.0,
                max_template_score=0.0,
                mean_template_score=0.0,
                threshold_used=self.threshold,
                target_fpr=self.target_fpr,
                liveness_passed=False,
                liveness_score=0.0,
                frames_analyzed=len(frames_bgr),
                rejection_reason=(
                    f"At least {self.min_frames} camera frames are required for 1:1 verification."
                ),
            )

        det = detector or FaceDetector()
        rec = recognizer or FaceRecognizer()

        observations: List[ProbeObservation] = []
        multi_face_frames = 0
        small_face_frames = 0

        for frame in frames_bgr:
            faces = det.detect_faces(
                frame,
                enable_tiling=False,
                tta_flip=True,
            )
            if not faces:
                continue
            if self.enforce_single_face and len(faces) > 1:
                # Filter out tiny background noise (<30px) before flagging co-presence
                significant = [
                    f
                    for f in faces
                    if (f.bbox[2] - f.bbox[0]) >= 32 and (f.bbox[3] - f.bbox[1]) >= 32
                ]
                if len(significant) > 1:
                    multi_face_frames += 1
                    continue

            primary = max(
                faces,
                key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]) * f.det_score,
            )
            fw = primary.bbox[2] - primary.bbox[0]
            fh = primary.bbox[3] - primary.bbox[1]
            if min(fw, fh) < self.min_face_size:
                small_face_frames += 1
                continue

            emb = primary.embedding
            if emb is None:
                emb = rec.extract_embedding(frame, primary)
            if emb is None:
                continue

            observations.append(
                ProbeObservation(frame_bgr=frame, face=primary, embedding=emb)
            )

        if multi_face_frames > 0 and len(observations) < self.min_frames:
            return Verification1To1Result(
                decision="REJECTED_QUALITY",
                verified=False,
                match_score=0.0,
                max_template_score=0.0,
                mean_template_score=0.0,
                threshold_used=self.threshold,
                target_fpr=self.target_fpr,
                liveness_passed=False,
                liveness_score=0.0,
                frames_analyzed=len(frames_bgr),
                valid_face_frames=len(observations),
                rejection_reason=(
                    "Multiple faces detected in camera frame. Only one person may be visible for 1:1 verification."
                ),
            )

        if len(observations) < self.min_frames:
            reason = (
                f"Face too small or far from camera (move closer so face is >= {self.min_face_size}px)."
                if small_face_frames > 0
                else f"Only {len(observations)} clear face frame(s) captured; need at least {self.min_frames}."
            )
            return Verification1To1Result(
                decision="REJECTED_QUALITY",
                verified=False,
                match_score=0.0,
                max_template_score=0.0,
                mean_template_score=0.0,
                threshold_used=self.threshold,
                target_fpr=self.target_fpr,
                liveness_passed=False,
                liveness_score=0.0,
                frames_analyzed=len(frames_bgr),
                valid_face_frames=len(observations),
                rejection_reason=reason,
            )

        return self.verify_observations(
            observations=observations,
            enrolled_embeddings=enrolled_embeddings,
            challenge_type=challenge_type,
            mirrored=mirrored,
            total_frames_analyzed=len(frames_bgr),
        )

    def verify_observations(
        self,
        observations: List[ProbeObservation],
        enrolled_embeddings: List[np.ndarray],
        challenge_type: str = "passive",
        mirrored: bool = True,
        total_frames_analyzed: Optional[int] = None,
    ) -> Verification1To1Result:
        """Run quality gating, liveness verification, and 1:1 ArcFace matching."""
        frames_count = (
            total_frames_analyzed
            if total_frames_analyzed is not None
            else len(observations)
        )
        mean_quality = float(np.mean([o.face.quality_score for o in observations]))
        if mean_quality < self.min_quality:
            return Verification1To1Result(
                decision="REJECTED_QUALITY",
                verified=False,
                match_score=0.0,
                max_template_score=0.0,
                mean_template_score=0.0,
                threshold_used=self.threshold,
                target_fpr=self.target_fpr,
                liveness_passed=False,
                liveness_score=0.0,
                face_quality_score=round(mean_quality, 4),
                frames_analyzed=frames_count,
                valid_face_frames=len(observations),
                rejection_reason=(
                    f"Face quality score ({mean_quality:.2f}) too low. Improve lighting and hold camera steady."
                ),
            )

        # Stage 1: Liveness & Anti-Spoofing
        liveness_samples = [
            LivenessFrameSample(
                frame_bgr=o.frame_bgr,
                face_crop_bgr=o.face.crop_bgr,
                bbox=o.face.bbox,
                landmarks=o.face.landmarks,
                det_score=o.face.det_score,
            )
            for o in observations
        ]
        liveness_res: LivenessResult = self.liveness_detector.evaluate(
            samples=liveness_samples,
            challenge_type=challenge_type,
            mirrored=mirrored,
        )

        # Compute 1:1 similarity even if spoofed so audit logs record full telemetry
        match_score, max_tpl, mean_tpl = self._compute_1to1_similarity(
            observations, enrolled_embeddings
        )

        if not liveness_res.passed:
            return Verification1To1Result(
                decision="REJECTED_SPOOF",
                verified=False,
                match_score=round(match_score, 4),
                max_template_score=round(max_tpl, 4),
                mean_template_score=round(mean_tpl, 4),
                threshold_used=self.threshold,
                target_fpr=self.target_fpr,
                liveness_passed=False,
                liveness_score=liveness_res.liveness_score,
                liveness_details=liveness_res.checks,
                face_quality_score=round(mean_quality, 4),
                frames_analyzed=frames_count,
                valid_face_frames=len(observations),
                rejection_reason=liveness_res.rejection_reason,
            )

        # Stage 2: Strict 1:1 Identity Match (FPR < 0.5% threshold)
        # Also verify at least 60% of individual probe frames clear a lower consistency floor
        # so one lucky noisy frame cannot carry a weak sequence.
        per_frame_best = [
            max(self.cosine_similarity(o.embedding, tpl) for tpl in enrolled_embeddings)
            for o in observations
        ]
        frame_consistency_ok = (
            sum(1 for s in per_frame_best if s >= (self.threshold - 0.05))
            >= max(2, int(np.ceil(len(observations) * 0.6)))
        )

        if match_score >= self.threshold and frame_consistency_ok:
            return Verification1To1Result(
                decision="VERIFIED",
                verified=True,
                match_score=round(match_score, 4),
                max_template_score=round(max_tpl, 4),
                mean_template_score=round(mean_tpl, 4),
                threshold_used=self.threshold,
                target_fpr=self.target_fpr,
                liveness_passed=True,
                liveness_score=liveness_res.liveness_score,
                liveness_details=liveness_res.checks,
                face_quality_score=round(mean_quality, 4),
                frames_analyzed=frames_count,
                valid_face_frames=len(observations),
                rejection_reason=None,
            )

        return Verification1To1Result(
            decision="REJECTED_MISMATCH",
            verified=False,
            match_score=round(match_score, 4),
            max_template_score=round(max_tpl, 4),
            mean_template_score=round(mean_tpl, 4),
            threshold_used=self.threshold,
            target_fpr=self.target_fpr,
            liveness_passed=True,
            liveness_score=liveness_res.liveness_score,
            liveness_details=liveness_res.checks,
            face_quality_score=round(mean_quality, 4),
            frames_analyzed=frames_count,
            valid_face_frames=len(observations),
            rejection_reason=(
                f"1:1 biometric mismatch (similarity {match_score:.3f} < required {self.threshold:.3f} for <0.5% FPR)."
            ),
        )

    def _compute_1to1_similarity(
        self,
        observations: List[ProbeObservation],
        enrolled_embeddings: List[np.ndarray],
    ) -> tuple[float, float, float]:
        """
        Compute quality-weighted fused probe embedding similarity against ONLY the
        claimed student's enrolled templates.
        """
        weights = np.array(
            [max(0.05, o.face.quality_score * o.face.det_score) for o in observations],
            dtype=np.float32,
        )
        weights /= np.sum(weights)

        fused = np.zeros_like(observations[0].embedding, dtype=np.float32)
        for w, obs in zip(weights, observations):
            vec = np.asarray(obs.embedding, dtype=np.float32).reshape(-1)
            norm = float(np.linalg.norm(vec))
            if norm > 0:
                vec = vec / norm
            fused += w * vec

        fused_norm = float(np.linalg.norm(fused))
        if fused_norm > 0:
            fused /= fused_norm

        tpl_scores = [
            self.cosine_similarity(fused, tpl) for tpl in enrolled_embeddings
        ]
        max_tpl = max(tpl_scores)
        mean_tpl = float(np.mean(tpl_scores))
        # Blend max template match and mean across enrolled templates for robustness
        # against one outlier enrollment photo while retaining multi-angle recall.
        final_score = 0.70 * max_tpl + 0.30 * mean_tpl
        return final_score, max_tpl, mean_tpl
