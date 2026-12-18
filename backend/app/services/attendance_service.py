from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models import (
    AttendanceRecord,
    AttendanceSession,
    AuditLog,
    Classroom,
    Student,
    User,
)
from app.schemas.attendance import (
    AttendanceRecordOut,
    AttendanceSessionDetailOut,
    AttendanceSessionSummaryOut,
    DetectionOverlayBox,
    UnknownFaceClusterOut,
)


def build_session_summary(
    db: Session, sess: AttendanceSession
) -> AttendanceSessionSummaryOut:
    cls = db.get(Classroom, sess.class_id)
    teacher = db.get(User, sess.teacher_id)
    records = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.session_id == sess.id)
        .all()
    )
    present = sum(1 for r in records if r.status == "PRESENT")
    unverified = sum(1 for r in records if r.status == "UNVERIFIED")
    absent = sum(1 for r in records if r.status == "ABSENT")
    total = len(records)

    return AttendanceSessionSummaryOut(
        id=sess.id,
        class_id=sess.class_id,
        class_name=cls.name if cls else "Unknown",
        teacher_id=sess.teacher_id,
        teacher_name=teacher.name if teacher else "Faculty",
        capture_timestamp=sess.capture_timestamp,
        processing_status=sess.processing_status,
        processing_progress=sess.processing_progress,
        processing_stage=sess.processing_stage,
        error_message=sess.error_message,
        approval_status=sess.approval_status,
        total_students=total,
        present_count=present,
        unverified_count=unverified,
        absent_count=absent,
        unknown_faces_count=sess.unknown_faces_count,
        duplicate_warnings_count=sess.duplicate_warnings_count,
        processing_duration_sec=sess.processing_duration_sec,
    )


def get_session_detail(db: Session, session_id: str) -> AttendanceSessionDetailOut:
    sess = db.get(AttendanceSession, session_id)
    if not sess:
        raise NotFoundError("AttendanceSession")

    summary = build_session_summary(db, sess)
    rec_rows = (
        db.query(AttendanceRecord, Student)
        .join(Student, AttendanceRecord.student_id == Student.id)
        .filter(AttendanceRecord.session_id == session_id)
        .order_by(Student.roll_number.asc())
        .all()
    )

    records_out = [
        AttendanceRecordOut(
            id=rec.id,
            session_id=rec.session_id,
            student_id=rec.student_id,
            roll_number=st.roll_number,
            full_name=st.full_name,
            status=rec.status,
            match_score=rec.match_score,
            detection_confidence=rec.detection_confidence,
            face_quality_score=rec.face_quality_score,
            frame_observations=rec.frame_observations,
            verification_method=rec.verification_method,
            seat_expected=rec.seat_expected,
            seat_observed=rec.seat_observed,
            seat_consistent=rec.seat_consistent,
            duplicate_warning=rec.duplicate_warning,
            liveness_passed=rec.liveness_passed,
            liveness_score=rec.liveness_score,
            liveness_challenge=rec.liveness_challenge,
            evidence_summary=rec.evidence_summary,
            face_crop_url=(
                f"/api/v1/attendance/media/{rec.face_crop_path}"
                if rec.face_crop_path
                else None
            ),
            reviewed_by=rec.reviewed_by,
            reviewed_at=rec.reviewed_at,
        )
        for rec, st in rec_rows
    ]

    preview_url = (
        f"/api/v1/attendance/media/{sess.preview_frame_path}"
        if sess.preview_frame_path
        else None
    )

    detections = [
        DetectionOverlayBox(**d) for d in (sess.detections_json or [])
    ]
    unknown_faces = [
        UnknownFaceClusterOut(**u) for u in (sess.unknown_faces_json or [])
    ]

    return AttendanceSessionDetailOut(
        **summary.model_dump(),
        preview_frame_url=preview_url,
        detections=detections,
        records=records_out,
        unknown_faces=unknown_faces,
    )


def review_attendance_record(
    db: Session,
    record_id: str,
    new_status: str,
    reviewer_id: str,
) -> AttendanceRecordOut:
    rec = db.get(AttendanceRecord, record_id)
    if not rec:
        raise NotFoundError("AttendanceRecord")

    prev_status = rec.status
    rec.status = new_status
    rec.verification_method = "teacher_manual_review"
    rec.reviewed_by = reviewer_id
    rec.reviewed_at = datetime.now(timezone.utc)
    if new_status != "UNVERIFIED":
        rec.duplicate_warning = False

    db.add(
        AuditLog(
            user_id=reviewer_id,
            action="attendance_record_reviewed",
            resource_type="attendance_record",
            resource_id=rec.id,
            details=f"Changed status from {prev_status} to {new_status}",
        )
    )
    db.commit()
    db.refresh(rec)

    st = db.get(Student, rec.student_id)
    return AttendanceRecordOut(
        id=rec.id,
        session_id=rec.session_id,
        student_id=rec.student_id,
        roll_number=st.roll_number if st else "",
        full_name=st.full_name if st else "",
        status=rec.status,
        match_score=rec.match_score,
        detection_confidence=rec.detection_confidence,
        face_quality_score=rec.face_quality_score,
        frame_observations=rec.frame_observations,
        verification_method=rec.verification_method,
        seat_expected=rec.seat_expected,
        seat_observed=rec.seat_observed,
        seat_consistent=rec.seat_consistent,
        duplicate_warning=rec.duplicate_warning,
        evidence_summary=rec.evidence_summary,
        reviewed_by=rec.reviewed_by,
        reviewed_at=rec.reviewed_at,
    )


def approve_attendance_session(
    db: Session, session_id: str, approver_id: str
) -> AttendanceSessionSummaryOut:
    sess = db.get(AttendanceSession, session_id)
    if not sess:
        raise NotFoundError("AttendanceSession")

    sess.approval_status = "approved"
    sess.approved_by = approver_id
    sess.approved_at = datetime.now(timezone.utc)

    db.add(
        AuditLog(
            user_id=approver_id,
            action="attendance_session_approved",
            resource_type="attendance_session",
            resource_id=sess.id,
        )
    )
    db.commit()
    db.refresh(sess)
    return build_session_summary(db, sess)
