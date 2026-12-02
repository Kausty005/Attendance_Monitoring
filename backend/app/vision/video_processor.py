from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import cv2
import numpy as np

from app.core.exceptions import BadRequestError
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ExtractedFrame:
    frame_index: int
    timestamp_sec: float
    image_bgr: np.ndarray


@dataclass
class VideoMetadata:
    fps: float
    frame_count: int
    duration_sec: float
    width: int
    height: int


class VideoProcessor:
    """Stage 1: Single-pass video ingestion, validation, and candidate frame extraction."""

    def __init__(self, max_candidate_frames: int = 10) -> None:
        self.max_candidate_frames = max_candidate_frames

    def extract_candidate_frames(
        self, video_path: Path
    ) -> tuple[VideoMetadata, List[ExtractedFrame]]:
        if not video_path.exists():
            raise BadRequestError("Video file does not exist.")

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise BadRequestError("Unable to open video file; format may be corrupt.")

        try:
            raw_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            # Chrome WebM MediaRecorder often reports 1000.0 (ms timebase); clamp bogus values
            fps = 30.0 if (raw_fps <= 0 or raw_fps > 120.0) else raw_fps
            reported_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

            frames: List[ExtractedFrame] = []
            if 0 < reported_count < 10_000_000:
                target_count = min(self.max_candidate_frames, max(1, reported_count))
                indices = set(
                    np.linspace(0, reported_count - 1, num=target_count, dtype=int).tolist()
                )
                idx = 0
                while True:
                    ok, frame = cap.read()
                    if not ok:
                        break
                    if idx in indices and not self._is_corrupt_frame(frame):
                        frames.append(
                            ExtractedFrame(
                                frame_index=idx,
                                timestamp_sec=round(idx / fps, 3),
                                image_bgr=frame.copy(),
                            )
                        )
                    idx += 1
                actual_count = max(reported_count, idx)
            else:
                # Single-pass reservoir/strided sampling when container frame count is missing (WebM)
                all_valid: List[ExtractedFrame] = []
                idx = 0
                stride = 1
                while True:
                    ok, frame = cap.read()
                    if not ok:
                        break
                    if width == 0 or height == 0:
                        height, width = frame.shape[:2]
                    if idx % stride == 0 and not self._is_corrupt_frame(frame):
                        all_valid.append(
                            ExtractedFrame(
                                frame_index=idx,
                                timestamp_sec=round(idx / fps, 3),
                                image_bgr=frame.copy(),
                            )
                        )
                        # Keep memory bounded if long video
                        if len(all_valid) > self.max_candidate_frames * 3:
                            all_valid = all_valid[::2]
                            stride *= 2
                    idx += 1

                actual_count = idx
                if all_valid:
                    pick = np.linspace(
                        0,
                        len(all_valid) - 1,
                        num=min(self.max_candidate_frames, len(all_valid)),
                        dtype=int,
                    )
                    frames = [all_valid[i] for i in pick]

            if not frames or width == 0 or height == 0:
                raise BadRequestError("Video contains no readable frames.")

            duration_sec = round(actual_count / fps, 2)
            meta = VideoMetadata(
                fps=fps,
                frame_count=actual_count,
                duration_sec=duration_sec,
                width=width,
                height=height,
            )
            logger.info(
                "Extracted %d candidate frames from %s (%.1fs, %dx%d)",
                len(frames),
                video_path.name,
                meta.duration_sec,
                meta.width,
                meta.height,
            )
            return meta, frames
        finally:
            cap.release()

    @staticmethod
    def _is_corrupt_frame(frame: Optional[np.ndarray]) -> bool:
        if frame is None or frame.size == 0 or frame.ndim != 3:
            return True
        if frame.shape[0] < 64 or frame.shape[1] < 64:
            return True
        if float(np.std(frame)) < 2.0:
            return True
        return False
