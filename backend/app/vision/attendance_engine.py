from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from app.vision.identity_fusion import FusedTrackIdentity


@dataclass
class StudentAttendanceDecision:
    student_id: str
    status: str  # 'PRESENT' or 'UNVERIFIED' (never auto 'ABSENT')
    match_score: Optional[float]
    detection_confidence: Optional[float]
    face_quality_score: Optional[float]
    frame_observations: int
    verification_method: str
    seat_expected: Optional[str]
    seat_observed: Optional[str]
    seat_consistent: Optional[bool]
    duplicate_warning: bool
    evidence_summary: str
    track_id: Optional[int]


def infer_seat_from_bbox(
    bbox_norm: tuple[float, float, float, float],
    rows: int,
    columns: int,
    camera_calibration: Optional[Dict[str, Any]],
) -> str:
    """
    Map normalized face bbox center to approximate classroom seat (Row-Col)
    using calibrated ROI. Used strictly as secondary supporting evidence.
    """
    roi = (camera_calibration or {}).get("roi") or {
        "x": 0.05,
        "y": 0.10,
        "width": 0.90,
        "height": 0.85,
    }
    cx = (bbox_norm[0] + bbox_norm[2]) / 2.0
    cy = (bbox_norm[1] + bbox_norm[3]) / 2.0

    rel_x = (cx - float(roi.get("x", 0.05))) / max(0.1, float(roi.get("width", 0.90)))
    rel_y = (cy - float(roi.get("y", 0.10))) / max(0.1, float(roi.get("height", 0.85)))

    rel_x = max(0.0, min(0.999, rel_x))
    rel_y = max(0.0, min(0.999, rel_y))

    col_idx = int(rel_x * columns) + 1
    row_idx = int(rel_y * rows) + 1
    return f"R{row_idx}-C{col_idx}"


class AttendanceDecisionEngine:
    """Stage 7 & 8: Seating-aware verification + safe attendance state assignment."""

    def evaluate(
        self,
        enrolled_student_ids: List[str],
        expected_seats: Dict[str, str],
        fused_tracks: List[FusedTrackIdentity],
        rows: int,
        columns: int,
        camera_calibration: Optional[Dict[str, Any]],
    ) -> List[StudentAttendanceDecision]:
        best_track_by_student: Dict[str, FusedTrackIdentity] = {}
        for tr in fused_tracks:
            if not tr.student_id:
                continue
            existing = best_track_by_student.get(tr.student_id)
            if existing is None or (tr.similarity_score or 0.0) > (
                existing.similarity_score or 0.0
            ):
                best_track_by_student[tr.student_id] = tr

        decisions: List[StudentAttendanceDecision] = []
        for sid in enrolled_student_ids:
            seat_exp = expected_seats.get(sid)
            tr = best_track_by_student.get(sid)

            if tr is None:
                # Never mark unrecognized/unseen students absent automatically
                decisions.append(
                    StudentAttendanceDecision(
                        student_id=sid,
                        status="UNVERIFIED",
                        match_score=None,
                        detection_confidence=None,
                        face_quality_score=None,
                        frame_observations=0,
                        verification_method="not_observed",
                        seat_expected=seat_exp,
                        seat_observed=None,
                        seat_consistent=None,
                        duplicate_warning=False,
                        evidence_summary="No matching face observed in captured frames; awaiting teacher review.",
                        track_id=None,
                    )
                )
                continue

            best_obs = tr.track.best_observation
            seat_obs = infer_seat_from_bbox(
                best_obs.bbox_norm, rows, columns, camera_calibration
            )
            seat_consistent: Optional[bool] = None
            if seat_exp:
                seat_consistent = seat_exp == seat_obs

            if tr.status == "matched" and not tr.duplicate_warning:
                status = "PRESENT"
                method = "arcface_multiframe"
                summary = tr.evidence_summary
                if seat_consistent is False:
                    summary += f" Note: observed near {seat_obs} (expected {seat_exp})."
            else:
                status = "UNVERIFIED"
                method = (
                    "duplicate_review_needed"
                    if tr.duplicate_warning
                    else "ambiguous_review_needed"
                )
                summary = tr.evidence_summary

            decisions.append(
                StudentAttendanceDecision(
                    student_id=sid,
                    status=status,
                    match_score=tr.similarity_score,
                    detection_confidence=tr.detection_confidence,
                    face_quality_score=tr.face_quality_score,
                    frame_observations=tr.frame_observations,
                    verification_method=method,
                    seat_expected=seat_exp,
                    seat_observed=seat_obs,
                    seat_consistent=seat_consistent,
                    duplicate_warning=tr.duplicate_warning,
                    evidence_summary=summary,
                    track_id=tr.track.track_id,
                )
            )

        return decisions
