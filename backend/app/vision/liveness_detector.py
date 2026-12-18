from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from app.core.config import get_settings


VALID_CHALLENGES = ("turn_left", "turn_right", "nod", "blink", "passive")


@dataclass
class LivenessFrameSample:
    """Per-frame facial observations passed into the liveness detector."""

    frame_bgr: np.ndarray
    face_crop_bgr: np.ndarray
    bbox: Tuple[float, float, float, float]
    landmarks: Optional[np.ndarray]  # (5, 2) in full-frame pixel coordinates
    det_score: float


@dataclass
class LivenessResult:
    """Structured liveness & anti-spoofing verdict."""

    passed: bool
    liveness_score: float
    challenge_type: str
    challenge_passed: bool
    passive_score: float
    rejection_reason: Optional[str] = None
    checks: Dict[str, Any] = field(default_factory=dict)


class LivenessDetector:
    """
    Hybrid Passive + Active Multi-Frame Liveness & Anti-Spoofing Detector.

    Passive signals:
    1. Temporal frame diversity (rejects frozen/identical static image injections).
    2. 3D micro-motion & landmark geometry variance (rejects rigid planar photos).
    3. Frequency-domain texture / screen Moire artifact analysis (2D FFT + Laplacian).
    4. YCrCb / HSV skin chrominance & specular glare distribution.
    5. Rectangular bezel / paper border detection around the face.

    Active challenge signals (across captured frame sequence):
    - turn_left / turn_right: 5-point yaw shift and peak head turn.
    - nod: vertical nose-to-eye pitch shift.
    - blink: eye-ROI vertical edge/darkness dip across consecutive frames.
    - passive: passive multi-frame liveness only (requires non-zero natural micro-motion).
    """

    def __init__(self, min_score: Optional[float] = None) -> None:
        settings = get_settings()
        self.min_score = (
            min_score if min_score is not None else settings.LIVENESS_MIN_SCORE
        )

    def evaluate(
        self,
        samples: List[LivenessFrameSample],
        challenge_type: str = "passive",
        mirrored: bool = True,
    ) -> LivenessResult:
        if len(samples) < 2:
            return LivenessResult(
                passed=False,
                liveness_score=0.0,
                challenge_type=challenge_type,
                challenge_passed=False,
                passive_score=0.0,
                rejection_reason="Insufficient frames for temporal liveness verification.",
                checks={"frame_count": len(samples)},
            )

        # 1. Temporal frame diversity check (blocks identical/static image replay)
        frame_diversity_score, mean_frame_diff = self._check_temporal_diversity(samples)
        if mean_frame_diff < 0.75:
            return LivenessResult(
                passed=False,
                liveness_score=0.05,
                challenge_type=challenge_type,
                challenge_passed=False,
                passive_score=0.05,
                rejection_reason="Static or frozen frames detected (possible photo/image injection).",
                checks={
                    "frame_diversity_score": round(frame_diversity_score, 4),
                    "mean_frame_diff": round(mean_frame_diff, 4),
                },
            )

        # 2. Passive texture, frequency (Moire), skin chrominance, and border checks
        texture_scores = []
        moire_scores = []
        skin_scores = []
        border_scores = []
        for s in samples:
            t_score, m_score = self._analyze_texture_and_frequency(s.face_crop_bgr)
            texture_scores.append(t_score)
            moire_scores.append(m_score)
            skin_scores.append(self._analyze_skin_chrominance(s.face_crop_bgr))
            border_scores.append(self._analyze_rectangular_border(s.frame_bgr, s.bbox))

        texture_score = float(np.mean(texture_scores))
        moire_score = float(np.mean(moire_scores))
        skin_score = float(np.mean(skin_scores))
        border_score = float(np.mean(border_scores))

        # 3. Micro-motion & non-rigid facial geometry variance
        motion_score, motion_metrics = self._analyze_landmark_dynamics(samples)

        passive_score = float(
            0.25 * frame_diversity_score
            + 0.25 * texture_score
            + 0.20 * moire_score
            + 0.15 * skin_score
            + 0.15 * border_score
        )
        # Penalize if planar/zero landmark motion on passive-only mode
        if challenge_type == "passive":
            passive_score = 0.75 * passive_score + 0.25 * motion_score

        passive_score = round(max(0.0, min(1.0, passive_score)), 4)

        # 4. Active challenge check
        challenge_passed, challenge_score, challenge_metrics = self._verify_challenge(
            samples=samples,
            challenge_type=challenge_type,
            mirrored=mirrored,
        )

        if challenge_type == "passive":
            overall_score = passive_score
        else:
            overall_score = round(0.55 * passive_score + 0.45 * challenge_score, 4)

        checks: Dict[str, Any] = {
            "frame_count": len(samples),
            "frame_diversity_score": round(frame_diversity_score, 4),
            "mean_frame_diff": round(mean_frame_diff, 4),
            "texture_score": round(texture_score, 4),
            "moire_score": round(moire_score, 4),
            "skin_score": round(skin_score, 4),
            "border_score": round(border_score, 4),
            "motion_score": round(motion_score, 4),
            "challenge_score": round(challenge_score, 4),
            **motion_metrics,
            **challenge_metrics,
        }

        rejection_reason: Optional[str] = None
        if not challenge_passed:
            rejection_reason = (
                f"Liveness challenge '{challenge_type}' not satisfied. "
                "Please follow the on-screen head/eye prompt naturally."
            )
        elif border_score < 0.35:
            rejection_reason = (
                "Screen or printed photo border detected around face (anti-spoof block)."
            )
        elif moire_score < 0.30 and texture_score < 0.35:
            rejection_reason = (
                "Screen replay / print moire pattern detected (anti-spoof block)."
            )
        elif overall_score < self.min_score:
            rejection_reason = (
                f"Liveness confidence ({overall_score:.2f}) below required threshold "
                f"({self.min_score:.2f})."
            )

        passed = rejection_reason is None and challenge_passed and overall_score >= self.min_score

        return LivenessResult(
            passed=passed,
            liveness_score=overall_score,
            challenge_type=challenge_type,
            challenge_passed=challenge_passed,
            passive_score=passive_score,
            rejection_reason=rejection_reason,
            checks=checks,
        )

    @staticmethod
    def _check_temporal_diversity(
        samples: List[LivenessFrameSample],
    ) -> Tuple[float, float]:
        """Compute mean absolute pixel difference across consecutive aligned face crops."""
        crops_gray = [
            cv2.resize(
                cv2.cvtColor(s.face_crop_bgr, cv2.COLOR_BGR2GRAY),
                (96, 96),
                interpolation=cv2.INTER_AREA,
            )
            for s in samples
        ]
        diffs = []
        for idx in range(1, len(crops_gray)):
            diff = float(
                np.mean(
                    np.abs(
                        crops_gray[idx].astype(np.float32)
                        - crops_gray[idx - 1].astype(np.float32)
                    )
                )
            )
            diffs.append(diff)
        mean_diff = float(np.mean(diffs)) if diffs else 0.0
        # Live webcam/phone bursts typically show 2.5 - 22.0 mean gray diff across frames
        score = min(1.0, max(0.0, (mean_diff - 0.5) / 6.0))
        return score, mean_diff

    @staticmethod
    def _analyze_texture_and_frequency(crop_bgr: np.ndarray) -> Tuple[float, float]:
        """
        Evaluate skin micro-texture sharpness (Laplacian) and 2D FFT high-frequency
        energy ratio to penalize blurred printouts and periodic LCD/OLED Moire grids.
        """
        gray = cv2.resize(
            cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY),
            (112, 112),
            interpolation=cv2.INTER_AREA,
        )
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        # Too low = blurry print/photo; moderate-to-high = natural skin pores/edges
        texture_score = min(1.0, max(0.1, lap_var / 140.0))

        # 2D FFT radial spectrum check
        f = np.fft.fftshift(np.fft.fft2(gray.astype(np.float32)))
        mag = np.abs(f)
        h, w = mag.shape
        cy, cx = h // 2, w // 2
        yy, xx = np.ogrid[:h, :w]
        dist = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)

        mid_band = mag[(dist >= 8) & (dist < 30)]
        high_band = mag[(dist >= 30) & (dist <= 54)]
        total_ac = float(np.sum(mag[dist >= 4])) + 1e-6
        high_ratio = float(np.sum(high_band)) / total_ac
        mid_ratio = float(np.sum(mid_band)) / total_ac

        # Screen Moire often creates sharp isolated peaks in high frequencies
        high_max_ratio = (
            float(np.max(high_band)) / (float(np.mean(high_band)) + 1e-6)
            if high_band.size > 0
            else 0.0
        )
        peak_penalty = max(0.0, (high_max_ratio - 14.0) / 16.0)

        # Balanced mid/high energy without sharp periodic spikes -> high score
        balance_score = min(1.0, max(0.15, (mid_ratio * 2.2) + (1.0 - abs(high_ratio - 0.16) * 2.5)))
        moire_score = max(0.05, min(1.0, balance_score - 0.45 * peak_penalty))
        return texture_score, moire_score

    @staticmethod
    def _analyze_skin_chrominance(crop_bgr: np.ndarray) -> float:
        """
        Check YCrCb skin-tone chrominance ratio and detect clipped specular screen glare.
        """
        resized = cv2.resize(crop_bgr, (96, 96), interpolation=cv2.INTER_AREA)
        ycrcb = cv2.cvtColor(resized, cv2.COLOR_BGR2YCrCb)
        y, cr, cb = cv2.split(ycrcb)

        skin_mask = (cr >= 130) & (cr <= 178) & (cb >= 75) & (cb <= 132)
        skin_ratio = float(np.mean(skin_mask))

        # Excessive saturated white pixels indicate screen glare / blown-out replay
        glare_ratio = float(np.mean(y >= 248))
        glare_penalty = max(0.0, (glare_ratio - 0.08) * 3.0)

        score = min(1.0, skin_ratio / 0.45) - glare_penalty
        return max(0.05, min(1.0, score))

    @staticmethod
    def _analyze_rectangular_border(
        frame_bgr: np.ndarray, bbox: Tuple[float, float, float, float]
    ) -> float:
        """
        Check an expanded region around the face bbox for strong horizontal/vertical
        straight edges typical of holding up a smartphone screen or printed paper.
        """
        h, w = frame_bgr.shape[:2]
        x1, y1, x2, y2 = bbox
        bw, bh = max(1.0, x2 - x1), max(1.0, y2 - y1)
        pad_x, pad_y = bw * 0.45, bh * 0.45

        rx1 = max(0, int(x1 - pad_x))
        ry1 = max(0, int(y1 - pad_y))
        rx2 = min(w, int(x2 + pad_x))
        ry2 = min(h, int(y2 + pad_y))
        if rx2 - rx1 < 40 or ry2 - ry1 < 40:
            return 0.75

        roi = cv2.resize(frame_bgr[ry1:ry2, rx1:rx2], (160, 160))
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 70, 160)

        # Mask out the inner face area so only the outer ring is checked for phone/paper bezels
        edges[36:124, 36:124] = 0
        lines = cv2.HoughLinesP(
            edges,
            rho=1,
            theta=np.pi / 180,
            threshold=45,
            minLineLength=55,
            maxLineGap=8,
        )
        if lines is None:
            return 1.0

        rect_lines = 0
        for line in np.asarray(lines).reshape(-1, 4):
            lx1, ly1, lx2, ly2 = line
            dx = abs(lx2 - lx1)
            dy = abs(ly2 - ly1)
            # Count nearly horizontal or nearly vertical long bezel lines
            if (dx > 50 and dy <= 6) or (dy > 50 and dx <= 6):
                rect_lines += 1

        if rect_lines >= 4:
            return 0.20
        if rect_lines >= 2:
            return 0.55
        return 0.95

    @staticmethod
    def _compute_pose_ratios(
        landmarks: np.ndarray,
    ) -> Tuple[float, float, float]:
        """
        From 5-point SCRFD landmarks (left_eye, right_eye, nose, left_mouth, right_mouth):
        Return (yaw_ratio, pitch_ratio, mouth_width_ratio).
        yaw_ratio < 0 -> nose shifted toward image-left; > 0 -> image-right.
        """
        le, re, nose, lm, rm = landmarks
        eye_dist = max(float(np.linalg.norm(re - le)), 1.0)
        eye_mid = 0.5 * (le + re)
        mouth_mid = 0.5 * (lm + rm)
        face_h = max(float(mouth_mid[1] - eye_mid[1]), 1.0)

        yaw = float(nose[0] - eye_mid[0]) / (0.5 * eye_dist)
        pitch = float(nose[1] - eye_mid[1]) / face_h
        mouth_w = float(np.linalg.norm(rm - lm)) / eye_dist
        return yaw, pitch, mouth_w

    def _analyze_landmark_dynamics(
        self, samples: List[LivenessFrameSample]
    ) -> Tuple[float, Dict[str, Any]]:
        yaws, pitches, mouths = [], [], []
        for s in samples:
            if s.landmarks is not None and s.landmarks.shape == (5, 2):
                y, p, m = self._compute_pose_ratios(s.landmarks)
                yaws.append(y)
                pitches.append(p)
                mouths.append(m)

        if len(yaws) < 2:
            return 0.4, {"yaw_span": 0.0, "pitch_span": 0.0, "mouth_span": 0.0}

        yaw_span = float(max(yaws) - min(yaws))
        pitch_span = float(max(pitches) - min(pitches))
        mouth_span = float(max(mouths) - min(mouths))

        combined_motion = yaw_span * 1.5 + pitch_span * 2.0 + mouth_span * 1.8
        motion_score = min(1.0, max(0.1, combined_motion / 0.22))
        return motion_score, {
            "yaw_span": round(yaw_span, 4),
            "pitch_span": round(pitch_span, 4),
            "mouth_span": round(mouth_span, 4),
        }

    def _verify_challenge(
        self,
        samples: List[LivenessFrameSample],
        challenge_type: str,
        mirrored: bool = True,
    ) -> Tuple[bool, float, Dict[str, Any]]:
        if challenge_type == "passive":
            return True, 1.0, {}

        poses = [
            self._compute_pose_ratios(s.landmarks)
            for s in samples
            if s.landmarks is not None and s.landmarks.shape == (5, 2)
        ]
        if len(poses) < 2:
            return False, 0.0, {"challenge_error": "missing_landmarks"}

        yaws = [p[0] for p in poses]
        pitches = [p[1] for p in poses]
        yaw_span = max(yaws) - min(yaws)
        pitch_span = max(pitches) - min(pitches)

        # If camera stream wasn't mirrored to match preview, left/right flip sign
        dir_sign = 1.0 if mirrored else -1.0

        if challenge_type == "turn_left":
            signed_min = min(y * dir_sign for y in yaws)
            passed = signed_min <= -0.11 and yaw_span >= 0.09
            score = min(1.0, max(0.0, (-signed_min / 0.20) * 0.6 + (yaw_span / 0.16) * 0.4))
            return passed, score, {"min_yaw": round(signed_min, 4), "yaw_span": round(yaw_span, 4)}

        if challenge_type == "turn_right":
            signed_max = max(y * dir_sign for y in yaws)
            passed = signed_max >= 0.11 and yaw_span >= 0.09
            score = min(1.0, max(0.0, (signed_max / 0.20) * 0.6 + (yaw_span / 0.16) * 0.4))
            return passed, score, {"max_yaw": round(signed_max, 4), "yaw_span": round(yaw_span, 4)}

        if challenge_type == "nod":
            passed = pitch_span >= 0.075
            score = min(1.0, max(0.0, pitch_span / 0.12))
            return passed, score, {"pitch_span": round(pitch_span, 4)}

        if challenge_type == "blink":
            eye_energies = []
            for s in samples:
                if s.landmarks is None or s.landmarks.shape != (5, 2):
                    continue
                energy = self._eye_open_energy(s.frame_bgr, s.landmarks)
                if energy is not None:
                    eye_energies.append(energy)
            if len(eye_energies) < 3:
                return False, 0.0, {"eye_samples": len(eye_energies)}
            peak = max(eye_energies)
            trough = min(eye_energies)
            dip_ratio = (peak - trough) / max(peak, 1e-5)
            passed = dip_ratio >= 0.16
            score = min(1.0, max(0.0, dip_ratio / 0.25))
            return passed, score, {"eye_dip_ratio": round(dip_ratio, 4)}

        # Fallback for unknown challenge name
        return False, 0.0, {"unknown_challenge": challenge_type}

    @staticmethod
    def _eye_open_energy(
        frame_bgr: np.ndarray, landmarks: np.ndarray
    ) -> Optional[float]:
        """Measure vertical gradient energy in both eye ROIs (drops sharply during a blink)."""
        h, w = frame_bgr.shape[:2]
        le, re = landmarks[0], landmarks[1]
        eye_dist = float(np.linalg.norm(re - le))
        if eye_dist < 12.0:
            return None

        rx = max(6, int(eye_dist * 0.22))
        ry = max(4, int(eye_dist * 0.14))

        energies = []
        for ex, ey in (le, re):
            x1 = max(0, int(ex - rx))
            y1 = max(0, int(ey - ry))
            x2 = min(w, int(ex + rx))
            y2 = min(h, int(ey + ry))
            if x2 - x1 < 8 or y2 - y1 < 6:
                continue
            patch = cv2.cvtColor(frame_bgr[y1:y2, x1:x2], cv2.COLOR_BGR2GRAY)
            patch = cv2.resize(patch, (32, 20), interpolation=cv2.INTER_AREA)
            sob_y = cv2.Sobel(patch, cv2.CV_32F, 0, 1, ksize=3)
            energies.append(float(np.mean(np.abs(sob_y))))

        return float(np.mean(energies)) if energies else None
