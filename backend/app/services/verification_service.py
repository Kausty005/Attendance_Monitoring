import json
import secrets
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, NotFoundError
from app.models import (
    AttendanceRecord,
    AttendanceSession,
    AuditLog,
    BiometricVerificationLog,
    Classroom,
    FaceEmbedding,
    LivenessChallenge,
    Student,
)
from app.schemas.verify import (
    BiometricMetricsResponse,
    ChallengeCreateRequest,
    ChallengeResponse,
    VerificationLogItem,
    Verify1To1Response,
)
from app.storage.embedding_storage import decrypt_embedding
from app.storage.video_storage import VideoStorage
from app.vision.liveness_detector import VALID_CHALLENGES
from app.vision.verifier_1to1 import Verifier1To1
from app.vision.video_processor import VideoProcessor

ACTIVE_CHALLENGES = ("turn_left", "turn_right", "nod", "blink")

CHALLENGE_INSTRUCTIONS = {
    "turn_left": "Slowly turn your head slightly to the LEFT while facing the camera.",
    "turn_right": "Slowly turn your head slightly to the RIGHT while facing the camera.",
    "nod": "Nod your head down and back up naturally.",
    "blink": "Look at the camera and blink naturally once or twice.",
    "passive": "Look straight into the front camera with steady lighting.",
}


def create_challenge(
    db: Session, payload: ChallengeCreateRequest
) -> ChallengeResponse:
    settings = get_settings()
    if payload.mode == "passive":
        if settings.REQUIRE_ACTIVE_LIVENESS:
            raise BadRequestError(
                "Active liveness challenge is required by security policy."
            )
        challenge_type = "passive"
    else:
        challenge_type = secrets.choice(ACTIVE_CHALLENGES)

    ttl = settings.CHALLENGE_TTL_SECONDS
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl)

    row = LivenessChallenge(
        student_id=payload.student_id,
        class_id=payload.class_id,
        challenge_type=challenge_type,
        used=False,
        expires_at=expires_at,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    return ChallengeResponse(
        challenge_id=row.id,
        challenge_type=challenge_type,
        instruction=CHALLENGE_INSTRUCTIONS[challenge_type],
        expires_at=expires_at,
        ttl_seconds=ttl,
    )


def _resolve_student(
    db: Session,
    class_id: Optional[str],
    student_id: Optional[str],
    roll_number: Optional[str],
) -> Student:
    if student_id:
        st = db.get(Student, student_id)
        if not st:
            raise NotFoundError("Student")
        if class_id and st.class_id != class_id:
            raise BadRequestError("Student does not belong to the selected class.")
        return st

    if class_id and roll_number:
        st = (
            db.query(Student)
            .filter(
                Student.class_id == class_id,
                Student.roll_number == roll_number.strip(),
            )
            .first()
        )
        if not st:
            raise NotFoundError("Student")
        return st

    raise BadRequestError(
        "Provide either student_id or both class_id and roll_number for 1:1 verification."
    )


def _decode_uploaded_frames(
    frames_bytes: List[bytes],
    video_bytes: Optional[bytes],
    video_filename: str,
    max_frames: int,
) -> List[np.ndarray]:
    decoded: List[np.ndarray] = []
    for raw in frames_bytes[:max_frames]:
        arr = np.frombuffer(raw, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is not None and img.size > 0:
            decoded.append(img)

    if decoded:
        return decoded

    if video_bytes:
        storage = VideoStorage()
        tmp_path = storage.save_upload(video_filename or "checkin.webm", video_bytes)
        try:
            proc = VideoProcessor(max_candidate_frames=max_frames)
            _, candidates = proc.extract_candidate_frames(tmp_path)
            return [c.image_bgr for c in candidates]
        finally:
            tmp_path.unlink(missing_ok=True)

    return []


def _get_or_create_today_session(
    db: Session, class_id: str, teacher_id: str
) -> AttendanceSession:
    today_start = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    existing = (
        db.query(AttendanceSession)
        .filter(
            AttendanceSession.class_id == class_id,
            AttendanceSession.capture_timestamp >= today_start,
        )
        .order_by(AttendanceSession.capture_timestamp.desc())
        .first()
    )
    if existing:
        return existing

    sess = AttendanceSession(
        class_id=class_id,
        teacher_id=teacher_id,
        processing_status="completed",
        processing_progress=100,
        processing_stage="1:1 Mobile Biometric Check-In Active",
        approval_status="pending_review",
    )
    db.add(sess)
    db.flush()

    # Initialize enrolled students as UNVERIFIED (never auto-ABSENT)
    active_students = (
        db.query(Student)
        .filter(Student.class_id == class_id, Student.status == "active")
        .all()
    )
    for st in active_students:
        db.add(
            AttendanceRecord(
                session_id=sess.id,
                student_id=st.id,
                status="UNVERIFIED",
                verification_method="awaiting_1to1_checkin",
                evidence_summary="Session opened for 1:1 mobile biometric verification.",
            )
        )
    db.flush()
    return sess


def verify_student_1to1(
    db: Session,
    actor_id: str,
    class_id: Optional[str] = None,
    student_id: Optional[str] = None,
    roll_number: Optional[str] = None,
    challenge_id: Optional[str] = None,
    challenge_type_override: Optional[str] = None,
    session_id: Optional[str] = None,
    mirrored: bool = True,
    frames_bytes: Optional[List[bytes]] = None,
    video_bytes: Optional[bytes] = None,
    video_filename: str = "checkin.webm",
    verifier: Optional[Verifier1To1] = None,
) -> Verify1To1Response:
    t0 = time.perf_counter()
    settings = get_settings()

    student = _resolve_student(db, class_id, student_id, roll_number)
    if student.status != "active":
        raise BadRequestError("Student account is inactive.")
    if not student.consent_obtained:
        raise BadRequestError("Student biometric consent has not been recorded.")

    # Validate & consume liveness challenge token if provided (or required by policy)
    challenge_type = "passive"
    if challenge_id:
        chal = db.get(LivenessChallenge, challenge_id)
        if not chal:
            raise BadRequestError("Invalid liveness challenge ID.")
        if chal.used:
            raise BadRequestError("Liveness challenge has already been used (replay blocked).")
        exp = chal.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > exp:
            raise BadRequestError("Liveness challenge expired. Request a new challenge.")
        if chal.student_id and chal.student_id != student.id:
            raise BadRequestError("Liveness challenge was issued for a different student.")
        chal.used = True
        challenge_type = chal.challenge_type
        db.flush()
    elif settings.REQUIRE_LIVENESS_CHALLENGE_TOKEN:
        raise BadRequestError(
            "A single-use liveness challenge_id from /api/v1/verify/challenge is required."
        )
    elif challenge_type_override:
        if challenge_type_override not in VALID_CHALLENGES:
            raise BadRequestError(f"Unsupported challenge type: {challenge_type_override}")
        challenge_type = challenge_type_override

    if settings.REQUIRE_ACTIVE_LIVENESS and challenge_type == "passive":
        raise BadRequestError(
            "Active liveness challenge is required by security policy."
        )

    # Decrypt ONLY the claimed student's reference embeddings (strict 1:1)
    emb_rows = (
        db.query(FaceEmbedding)
        .filter(FaceEmbedding.student_id == student.id)
        .all()
    )
    enrolled_embeddings = [decrypt_embedding(er.encrypted_embedding) for er in emb_rows]

    frames_bgr = _decode_uploaded_frames(
        frames_bytes=frames_bytes or [],
        video_bytes=video_bytes,
        video_filename=video_filename,
        max_frames=settings.MAX_VERIFICATION_FRAMES,
    )

    engine = verifier or Verifier1To1()
    res = engine.verify_frames(
        frames_bgr=frames_bgr,
        enrolled_embeddings=enrolled_embeddings,
        challenge_type=challenge_type,
        mirrored=mirrored,
    )
    processing_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    attendance_marked = False
    target_session_id: Optional[str] = None

    if res.verified:
        if session_id:
            sess = db.get(AttendanceSession, session_id)
            if not sess:
                raise NotFoundError("AttendanceSession")
        else:
            sess = _get_or_create_today_session(db, student.class_id, actor_id)
        target_session_id = sess.id

        rec = (
            db.query(AttendanceRecord)
            .filter(
                AttendanceRecord.session_id == sess.id,
                AttendanceRecord.student_id == student.id,
            )
            .first()
        )
        summary = (
            f"1:1 verified ({challenge_type} liveness={res.liveness_score:.2f}, "
            f"similarity={res.match_score:.3f} >= {res.threshold_used:.3f} @ FPR<0.5%)."
        )
        if rec is None:
            rec = AttendanceRecord(
                session_id=sess.id,
                student_id=student.id,
                status="PRESENT",
                match_score=res.match_score,
                face_quality_score=res.face_quality_score,
                frame_observations=res.valid_face_frames,
                verification_method="1to1_biometric_liveness",
                liveness_passed=True,
                liveness_score=res.liveness_score,
                liveness_challenge=challenge_type,
                evidence_summary=summary,
            )
            db.add(rec)
        else:
            rec.status = "PRESENT"
            rec.match_score = res.match_score
            rec.face_quality_score = res.face_quality_score
            rec.frame_observations = res.valid_face_frames
            rec.verification_method = "1to1_biometric_liveness"
            rec.liveness_passed = True
            rec.liveness_score = res.liveness_score
            rec.liveness_challenge = challenge_type
            rec.duplicate_warning = False
            rec.evidence_summary = summary

        attendance_marked = True

    log = BiometricVerificationLog(
        student_id=student.id,
        class_id=student.class_id,
        session_id=target_session_id,
        actor_id=actor_id,
        decision=res.decision,
        verified=res.verified,
        match_score=res.match_score,
        threshold_used=res.threshold_used,
        liveness_passed=res.liveness_passed,
        liveness_score=res.liveness_score,
        challenge_type=challenge_type,
        face_quality_score=res.face_quality_score,
        frames_analyzed=res.frames_analyzed,
        processing_ms=processing_ms,
        rejection_reason=res.rejection_reason,
        liveness_details_json=res.liveness_details,
    )
    db.add(log)
    db.add(
        AuditLog(
            user_id=actor_id,
            action=f"verify_1to1_{res.decision.lower()}",
            resource_type="student",
            resource_id=student.id,
            details=(
                f"1:1 check-in {res.decision} for {student.roll_number} "
                f"(score={res.match_score:.3f}, liveness={res.liveness_score:.2f}, "
                f"challenge={challenge_type})"
            ),
        )
    )
    db.commit()
    db.refresh(log)

    return Verify1To1Response(
        log_id=log.id,
        session_id=target_session_id,
        student_id=student.id,
        roll_number=student.roll_number,
        full_name=student.full_name,
        decision=res.decision,
        verified=res.verified,
        match_score=res.match_score,
        max_template_score=res.max_template_score,
        mean_template_score=res.mean_template_score,
        threshold_used=res.threshold_used,
        target_fpr=res.target_fpr,
        liveness_passed=res.liveness_passed,
        liveness_score=res.liveness_score,
        challenge_type=challenge_type,
        liveness_details=res.liveness_details,
        face_quality_score=res.face_quality_score,
        frames_analyzed=res.frames_analyzed,
        valid_face_frames=res.valid_face_frames,
        processing_ms=processing_ms,
        attendance_marked=attendance_marked,
        rejection_reason=res.rejection_reason,
    )


def _load_calibration_report() -> Optional[Dict[str, Any]]:
    settings = get_settings()
    candidates = [
        Path(__file__).resolve().parent.parent / "vision" / "calibration_report.json",
        settings.STORAGE_ROOT / "calibration_report.json",
    ]
    for p in candidates:
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                return None
    return None


def get_biometric_metrics(db: Session) -> BiometricMetricsResponse:
    settings = get_settings()
    logs = db.query(BiometricVerificationLog).all()
    total = len(logs)
    verified = sum(1 for l in logs if l.decision == "VERIFIED")
    mismatch = sum(1 for l in logs if l.decision == "REJECTED_MISMATCH")
    spoof = sum(1 for l in logs if l.decision == "REJECTED_SPOOF")
    quality = sum(1 for l in logs if l.decision == "REJECTED_QUALITY")

    verified_scores = [l.match_score for l in logs if l.verified]
    liveness_scores = [l.liveness_score for l in logs if l.frames_analyzed > 0]

    return BiometricMetricsResponse(
        total_attempts=total,
        verified_count=verified,
        rejected_mismatch_count=mismatch,
        rejected_spoof_count=spoof,
        rejected_quality_count=quality,
        spoof_block_rate=round((spoof / total) * 100.0, 2) if total > 0 else 0.0,
        avg_match_score_verified=(
            round(float(np.mean(verified_scores)), 4) if verified_scores else None
        ),
        avg_liveness_score=(
            round(float(np.mean(liveness_scores)), 4) if liveness_scores else None
        ),
        configured_threshold=settings.VERIFICATION_1TO1_THRESHOLD,
        target_fpr=settings.TARGET_FPR,
        calibration_report=_load_calibration_report(),
    )


def list_verification_logs(
    db: Session,
    class_id: Optional[str] = None,
    limit: int = 30,
) -> List[VerificationLogItem]:
    query = (
        db.query(BiometricVerificationLog, Student, Classroom)
        .join(Student, BiometricVerificationLog.student_id == Student.id)
        .join(Classroom, BiometricVerificationLog.class_id == Classroom.id)
    )
    if class_id:
        query = query.filter(BiometricVerificationLog.class_id == class_id)

    rows = (
        query.order_by(BiometricVerificationLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        VerificationLogItem(
            id=log.id,
            student_id=log.student_id,
            roll_number=st.roll_number,
            full_name=st.full_name,
            class_id=log.class_id,
            class_name=cls.name,
            session_id=log.session_id,
            decision=log.decision,
            verified=log.verified,
            match_score=log.match_score,
            threshold_used=log.threshold_used,
            liveness_passed=log.liveness_passed,
            liveness_score=log.liveness_score,
            challenge_type=log.challenge_type,
            face_quality_score=log.face_quality_score,
            frames_analyzed=log.frames_analyzed,
            processing_ms=log.processing_ms,
            rejection_reason=log.rejection_reason,
            created_at=log.created_at,
        )
        for log, st, cls in rows
    ]
