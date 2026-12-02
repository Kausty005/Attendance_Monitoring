from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np

from app.vision.embedding_matcher import EmbeddingMatcher, MatchCandidate
from app.vision.face_tracker import FaceTrack


@dataclass
class FusedTrackIdentity:
    track: FaceTrack
    student_id: Optional[str]
    similarity_score: Optional[float]
    detection_confidence: float
    face_quality_score: float
    frame_observations: int
    status: str  # 'matched' | 'uncertain' | 'unknown' | 'duplicate'
    duplicate_warning: bool
    best_candidate_id: Optional[str]
    best_candidate_similarity: Optional[float]
    evidence_summary: str


class IdentityFusionEngine:
    """
    Combines multi-frame observations per track using quality-weighted
    embedding fusion (not naive equal averaging) and resolves duplicate identities.
    """

    def fuse_tracks(
        self,
        tracks: List[FaceTrack],
        matcher: EmbeddingMatcher,
    ) -> List[FusedTrackIdentity]:
        fused: List[FusedTrackIdentity] = []

        for track in tracks:
            valid_obs = [o for o in track.observations if o.embedding is not None]
            best_obs = track.best_observation
            avg_det = sum(o.det_score for o in track.observations) / max(
                1, len(track.observations)
            )
            avg_qual = sum(o.quality_score for o in track.observations) / max(
                1, len(track.observations)
            )

            if not valid_obs:
                fused.append(
                    FusedTrackIdentity(
                        track=track,
                        student_id=None,
                        similarity_score=None,
                        detection_confidence=round(avg_det, 4),
                        face_quality_score=round(avg_qual, 4),
                        frame_observations=len(track.observations),
                        status="unknown",
                        duplicate_warning=False,
                        best_candidate_id=None,
                        best_candidate_similarity=None,
                        evidence_summary="Detected face lacked usable alignment landmarks.",
                    )
                )
                continue

            # Quality-weighted embedding fusion
            weights = np.array(
                [max(0.05, o.quality_score * 0.7 + o.det_score * 0.3) for o in valid_obs],
                dtype=np.float32,
            )
            weights = weights / np.sum(weights)
            stacked = np.vstack([o.embedding for o in valid_obs if o.embedding is not None])
            fused_vec = np.sum(stacked * weights[:, None], axis=0)
            norm = float(np.linalg.norm(fused_vec))
            if norm > 0:
                fused_vec = fused_vec / norm

            match: Optional[MatchCandidate] = matcher.match(fused_vec)
            if match is None:
                fused.append(
                    FusedTrackIdentity(
                        track=track,
                        student_id=None,
                        similarity_score=None,
                        detection_confidence=round(avg_det, 4),
                        face_quality_score=round(avg_qual, 4),
                        frame_observations=len(track.observations),
                        status="unknown",
                        duplicate_warning=False,
                        best_candidate_id=None,
                        best_candidate_similarity=None,
                        evidence_summary="No registered reference embeddings available.",
                    )
                )
                continue

            if match.is_confident:
                fused.append(
                    FusedTrackIdentity(
                        track=track,
                        student_id=match.student_id,
                        similarity_score=match.similarity,
                        detection_confidence=round(avg_det, 4),
                        face_quality_score=round(best_obs.quality_score, 4),
                        frame_observations=len(track.observations),
                        status="matched",
                        duplicate_warning=False,
                        best_candidate_id=match.student_id,
                        best_candidate_similarity=match.similarity,
                        evidence_summary=(
                            f"Quality-weighted ArcFace match across {len(track.observations)} frame(s); "
                            f"cosine similarity {match.similarity:.3f}."
                        ),
                    )
                )
            elif match.is_ambiguous:
                fused.append(
                    FusedTrackIdentity(
                        track=track,
                        student_id=match.student_id,
                        similarity_score=match.similarity,
                        detection_confidence=round(avg_det, 4),
                        face_quality_score=round(best_obs.quality_score, 4),
                        frame_observations=len(track.observations),
                        status="uncertain",
                        duplicate_warning=False,
                        best_candidate_id=match.student_id,
                        best_candidate_similarity=match.similarity,
                        evidence_summary=(
                            f"Ambiguous match ({match.similarity:.3f} vs runner-up "
                            f"{match.second_best_similarity:.3f}); requires teacher review."
                        ),
                    )
                )
            else:
                fused.append(
                    FusedTrackIdentity(
                        track=track,
                        student_id=None,
                        similarity_score=match.similarity,
                        detection_confidence=round(avg_det, 4),
                        face_quality_score=round(best_obs.quality_score, 4),
                        frame_observations=len(track.observations),
                        status="unknown",
                        duplicate_warning=False,
                        best_candidate_id=match.student_id,
                        best_candidate_similarity=match.similarity,
                        evidence_summary=(
                            f"Below recognition threshold (best similarity {match.similarity:.3f})."
                        ),
                    )
                )

        # Duplicate identity check: if >1 track maps to the same student_id
        by_student: Dict[str, List[FusedTrackIdentity]] = {}
        for item in fused:
            if item.student_id:
                by_student.setdefault(item.student_id, []).append(item)

        for sid, items in by_student.items():
            if len(items) > 1:
                items.sort(key=lambda x: x.similarity_score or 0.0, reverse=True)
                for idx, item in enumerate(items):
                    item.duplicate_warning = True
                    item.status = "duplicate"
                    item.evidence_summary += (
                        f" Duplicate identity alert ({len(items)} tracks matched; "
                        f"rank #{idx + 1})."
                    )

        return fused
