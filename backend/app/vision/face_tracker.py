from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np

from app.vision.face_detector import DetectedFace


@dataclass
class TrackObservation:
    frame_index: int
    timestamp_sec: float
    bbox_norm: tuple[float, float, float, float]
    det_score: float
    quality_score: float
    embedding: Optional[np.ndarray]
    crop_bgr: np.ndarray


@dataclass
class FaceTrack:
    track_id: int
    observations: List[TrackObservation] = field(default_factory=list)
    last_bbox_norm: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    missed_frames: int = 0
    _rep_embedding: Optional[np.ndarray] = None

    def update(self, obs: TrackObservation) -> None:
        self.observations.append(obs)
        self.last_bbox_norm = obs.bbox_norm
        self.missed_frames = 0
        self._rep_embedding = self._compute_rep_embedding()

    def _compute_rep_embedding(self) -> Optional[np.ndarray]:
        valid = [o for o in self.observations if o.embedding is not None]
        if not valid:
            return None
        weights = np.array(
            [max(0.05, o.quality_score * 0.7 + o.det_score * 0.3) for o in valid],
            dtype=np.float32,
        )
        weights /= np.sum(weights)
        stacked = np.vstack([o.embedding for o in valid if o.embedding is not None])
        vec = np.sum(stacked * weights[:, None], axis=0)
        norm = float(np.linalg.norm(vec))
        return vec / norm if norm > 0 else vec

    @property
    def representative_embedding(self) -> Optional[np.ndarray]:
        return self._rep_embedding

    @property
    def best_observation(self) -> TrackObservation:
        return max(
            self.observations,
            key=lambda o: o.quality_score * 0.7 + o.det_score * 0.3,
        )

    def bbox_for_frame(self, frame_index: int) -> Optional[tuple[float, float, float, float]]:
        for obs in self.observations:
            if obs.frame_index == frame_index:
                return obs.bbox_norm
        return None


def _iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ix1 = max(a[0], b[0])
    iy1 = max(a[1], b[1])
    ix2 = min(a[2], b[2])
    iy2 = min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area_a = max(1e-6, (a[2] - a[0]) * (a[3] - a[1]))
    area_b = max(1e-6, (b[2] - b[0]) * (b[3] - b[1]))
    return inter / (area_a + area_b - inter + 1e-6)


def _center_dist(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ax = (a[0] + a[2]) * 0.5
    ay = (a[1] + a[3]) * 0.5
    bx = (b[0] + b[2]) * 0.5
    by = (b[1] + b[3]) * 0.5
    return float(np.hypot(ax - bx, ay - by))


class ByteFaceTracker:
    """
    Stage 6: Appearance-aware ByteTrack multi-frame face tracker.
    Combines IoU + normalized center proximity + ArcFace cosine similarity
    to maintain stable tracks even during handheld camera panning.
    """

    def __init__(
        self,
        high_thresh: float = 0.55,
        iou_thresh: float = 0.20,
        appearance_thresh: float = 0.48,
        max_lost: int = 8,
    ) -> None:
        self.high_thresh = high_thresh
        self.iou_thresh = iou_thresh
        self.appearance_thresh = appearance_thresh
        self.max_lost = max_lost
        self._next_id = 1
        self._active_tracks: List[FaceTrack] = []
        self._all_tracks: List[FaceTrack] = []

    def update(
        self,
        frame_index: int,
        timestamp_sec: float,
        detections: List[DetectedFace],
    ) -> List[FaceTrack]:
        high_dets = [d for d in detections if d.det_score >= self.high_thresh]
        low_dets = [d for d in detections if d.det_score < self.high_thresh]

        matched_track_ids: set[int] = set()
        unmatched_high = self._match_stage(
            high_dets, frame_index, timestamp_sec, matched_track_ids
        )
        self._match_stage(
            low_dets, frame_index, timestamp_sec, matched_track_ids
        )

        # Spawn new tracks only for unmatched high-confidence detections
        for det in unmatched_high:
            track = FaceTrack(track_id=self._next_id)
            self._next_id += 1
            track.update(
                TrackObservation(
                    frame_index=frame_index,
                    timestamp_sec=timestamp_sec,
                    bbox_norm=det.bbox_norm,
                    det_score=det.det_score,
                    quality_score=det.quality_score,
                    embedding=det.embedding,
                    crop_bgr=det.crop_bgr,
                )
            )
            self._active_tracks.append(track)
            self._all_tracks.append(track)

        surviving: List[FaceTrack] = []
        for tr in self._active_tracks:
            if tr.track_id not in matched_track_ids:
                tr.missed_frames += 1
            if tr.missed_frames <= self.max_lost:
                surviving.append(tr)
        self._active_tracks = surviving
        return self._all_tracks

    def _match_stage(
        self,
        dets: List[DetectedFace],
        frame_index: int,
        timestamp_sec: float,
        matched_track_ids: set[int],
    ) -> List[DetectedFace]:
        unmatched: List[DetectedFace] = []
        for det in dets:
            best_track: Optional[FaceTrack] = None
            best_cost_score = 0.0
            for tr in self._active_tracks:
                if tr.track_id in matched_track_ids:
                    continue
                iou_val = _iou(tr.last_bbox_norm, det.bbox_norm)
                dist = _center_dist(tr.last_bbox_norm, det.bbox_norm)
                app_sim = 0.0
                if det.embedding is not None and tr.representative_embedding is not None:
                    app_sim = float(np.dot(det.embedding, tr.representative_embedding))

                # Match if spatially overlapping OR high appearance similarity within pan radius
                spatial_ok = iou_val >= self.iou_thresh
                appearance_ok = (app_sim >= self.appearance_thresh) and (dist <= 0.35)
                if not (spatial_ok or appearance_ok):
                    continue

                combined = iou_val * 0.45 + max(0.0, app_sim) * 0.55
                if combined > best_cost_score:
                    best_cost_score = combined
                    best_track = tr

            if best_track is not None:
                best_track.update(
                    TrackObservation(
                        frame_index=frame_index,
                        timestamp_sec=timestamp_sec,
                        bbox_norm=det.bbox_norm,
                        det_score=det.det_score,
                        quality_score=det.quality_score,
                        embedding=det.embedding,
                        crop_bgr=det.crop_bgr,
                    )
                )
                matched_track_ids.add(best_track.track_id)
            else:
                unmatched.append(det)
        return unmatched

    def get_tracks(self, merge_fragmented: bool = True) -> List[FaceTrack]:
        if not merge_fragmented or len(self._all_tracks) <= 1:
            return self._all_tracks

        # Consolidate fragmented tracks of the same person across frames
        merged: List[FaceTrack] = []
        for tr in self._all_tracks:
            tr_emb = tr.representative_embedding
            tr_frames = {o.frame_index for o in tr.observations}
            target: Optional[FaceTrack] = None
            best_sim = 0.0
            if tr_emb is not None:
                for cand in merged:
                    cand_emb = cand.representative_embedding
                    if cand_emb is None:
                        continue
                    # Do not merge two faces visible in the exact same frame
                    cand_frames = {o.frame_index for o in cand.observations}
                    if not tr_frames.isdisjoint(cand_frames):
                        continue
                    sim = float(np.dot(tr_emb, cand_emb))
                    if sim >= 0.54 and sim > best_sim:
                        best_sim = sim
                        target = cand

            if target is not None:
                for obs in tr.observations:
                    target.update(obs)
            else:
                merged.append(tr)
        return merged
