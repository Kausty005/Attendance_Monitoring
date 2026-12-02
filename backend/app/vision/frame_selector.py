from dataclasses import dataclass
from typing import List

import cv2
import numpy as np

from app.vision.video_processor import ExtractedFrame


@dataclass
class FrameQualityMetrics:
    frame_index: int
    timestamp_sec: float
    sharpness_laplacian: float
    brightness: float
    contrast: float
    composite_score: float


@dataclass
class ScoredFrame:
    frame: ExtractedFrame
    metrics: FrameQualityMetrics


class FrameSelector:
    """Stage 2: OpenCV-based frame quality assessment & intelligent selection."""

    def assess_frame(self, frame: ExtractedFrame) -> FrameQualityMetrics:
        gray = cv2.cvtColor(frame.image_bgr, cv2.COLOR_BGR2GRAY)
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        brightness = float(np.mean(gray))
        contrast = float(np.std(gray))

        # Normalize sharpness (typical classroom 4K/1080p Laplacian variance 30..400+)
        sharp_norm = min(1.0, lap_var / 250.0)
        # Ideal mean brightness around 110..155
        exposure_penalty = abs(brightness - 130.0) / 130.0
        exposure_score = max(0.0, 1.0 - exposure_penalty)
        contrast_norm = min(1.0, contrast / 65.0)

        composite = 0.55 * sharp_norm + 0.25 * exposure_score + 0.20 * contrast_norm
        return FrameQualityMetrics(
            frame_index=frame.frame_index,
            timestamp_sec=frame.timestamp_sec,
            sharpness_laplacian=round(lap_var, 2),
            brightness=round(brightness, 2),
            contrast=round(contrast, 2),
            composite_score=round(composite, 4),
        )

    def select_top_frames(
        self,
        candidates: List[ExtractedFrame],
        max_selected: int = 10,
    ) -> List[ScoredFrame]:
        scored = [
            ScoredFrame(frame=f, metrics=self.assess_frame(f))
            for f in candidates
        ]
        # Sort by quality descending, take top max_selected, then restore chronological order
        top = sorted(scored, key=lambda s: s.metrics.composite_score, reverse=True)[
            :max_selected
        ]
        return sorted(top, key=lambda s: s.frame.frame_index)
