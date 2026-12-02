import csv
import io
from typing import List, Optional

import cv2
import numpy as np
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, NotFoundError
from app.models import (
    AttendanceRecord,
    AttendanceSession,
    AuditLog,
    Classroom,
    FaceEmbedding,
    Student,
)
from app.schemas.student import (
    BulkImportResponse,
    ReferenceUploadResponse,
    StudentAttendanceHistoryItem,
    StudentCreate,
    StudentOut,
    StudentUpdate,
)
from app.storage.embedding_storage import encrypt_embedding
from app.storage.image_storage import ImageStorage
from app.vision.face_detector import FaceDetector
from app.vision.face_recognizer import FaceRecognizer
from app.vision.image_enhancer import ImageEnhancer


def _to_student_out(db: Session, st: Student) -> StudentOut:
    emb_count = (
        db.query(FaceEmbedding).filter(FaceEmbedding.student_id == st.id).count()
    )
    cls = db.get(Classroom, st.class_id)
    return StudentOut(
        id=st.id,
        roll_number=st.roll_number,
        full_name=st.full_name,
        class_id=st.class_id,
        class_name=cls.name if cls else None,
        status=st.status,
        consent_obtained=st.consent_obtained,
        embedding_count=emb_count,
        reference_image_count=st.reference_image_count,
        created_at=st.created_at,
    )


def list_students(
    db: Session,
    class_id: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
) -> List[StudentOut]:
    query = db.query(Student)
    if class_id:
        query = query.filter(Student.class_id == class_id)
    if status:
        query = query.filter(Student.status == status)
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                Student.full_name.ilike(pattern),
                Student.roll_number.ilike(pattern),
            )
        )
    students = query.order_by(Student.roll_number.asc()).all()
    return [_to_student_out(db, st) for st in students]


def create_student(
    db: Session, payload: StudentCreate, actor_id: str
) -> StudentOut:
    if not db.get(Classroom, payload.class_id):
        raise NotFoundError("Classroom")

    dup = (
        db.query(Student)
        .filter(
            Student.class_id == payload.class_id,
            Student.roll_number == payload.roll_number,
        )
        .first()
    )
    if dup:
        raise BadRequestError(
            f"Roll number '{payload.roll_number}' already exists in this class."
        )

    st = Student(
        roll_number=payload.roll_number,
        full_name=payload.full_name,
        class_id=payload.class_id,
        consent_obtained=payload.consent_obtained,
    )
    db.add(st)
    db.add(
        AuditLog(
            user_id=actor_id,
            action="student_created",
            resource_type="student",
            resource_id=st.id,
            details=f"Added student {st.roll_number} ({st.full_name})",
        )
    )
    db.commit()
    db.refresh(st)
    return _to_student_out(db, st)


def update_student(
    db: Session, student_id: str, payload: StudentUpdate, actor_id: str
) -> StudentOut:
    st = db.get(Student, student_id)
    if not st:
        raise NotFoundError("Student")

    if payload.roll_number is not None:
        st.roll_number = payload.roll_number
    if payload.full_name is not None:
        st.full_name = payload.full_name
    if payload.class_id is not None:
        if not db.get(Classroom, payload.class_id):
            raise NotFoundError("Classroom")
        st.class_id = payload.class_id
    if payload.status is not None:
        st.status = payload.status
    if payload.consent_obtained is not None:
        st.consent_obtained = payload.consent_obtained

    db.add(
        AuditLog(
            user_id=actor_id,
            action="student_updated",
            resource_type="student",
            resource_id=st.id,
        )
    )
    db.commit()
    db.refresh(st)
    return _to_student_out(db, st)


def delete_student(db: Session, student_id: str, actor_id: str) -> None:
    st = db.get(Student, student_id)
    if not st:
        raise NotFoundError("Student")
    db.add(
        AuditLog(
            user_id=actor_id,
            action="student_deleted",
            resource_type="student",
            resource_id=st.id,
            details=f"Deleted student {st.roll_number} and biometric embeddings",
        )
    )
    db.delete(st)
    db.commit()


def enroll_reference_images(
    db: Session,
    student_id: str,
    files_bytes: List[tuple[str, bytes]],
    consent_confirmed: bool,
    actor_id: str,
) -> ReferenceUploadResponse:
    if not consent_confirmed:
        raise BadRequestError(
            "Explicit student/institutional consent is required before biometric enrollment."
        )

    st = db.get(Student, student_id)
    if not st:
        raise NotFoundError("Student")

    if not files_bytes:
        raise BadRequestError("No reference image files were provided.")

    settings = get_settings()
    image_storage = ImageStorage()
    detector = FaceDetector()
    recognizer = FaceRecognizer()
    enhancer = ImageEnhancer()

    created_count = 0
    for filename, raw in files_bytes:
        arr = np.frombuffer(raw, dtype=np.uint8)
        img_bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img_bgr is None:
            continue

        detections = detector.detect_faces(
            img_bgr,
            enable_tiling=False,
            det_thresh_override=0.35,
            tta_flip=True,
        )
        if not detections:
            enhanced = enhancer.enhance_frame_for_detection(img_bgr)
            detections = detector.detect_faces(
                enhanced,
                enable_tiling=False,
                det_thresh_override=0.30,
                tta_flip=True,
            )
        if not detections:
            continue

        # Select the largest/highest-confidence face in the reference photograph
        best = max(
            detections,
            key=lambda d: (d.bbox[2] - d.bbox[0]) * (d.bbox[3] - d.bbox[1]) * d.det_score,
        )
        emb = recognizer.extract_embedding(img_bgr, best)
        if emb is None:
            continue

        ext = ".jpg" if not filename.lower().endswith(".png") else ".png"
        image_storage.save_reference_image(student_id, raw, ext=ext)

        encrypted = encrypt_embedding(emb)
        db.add(
            FaceEmbedding(
                student_id=st.id,
                encrypted_embedding=encrypted,
                model_version=settings.INSIGHTFACE_MODEL_PACK,
                quality_score=best.quality_score,
            )
        )
        st.reference_image_count += 1
        created_count += 1

    if created_count == 0:
        raise BadRequestError(
            "No clear face was detected in the uploaded reference photos. Please upload a clear frontal photo."
        )

    st.consent_obtained = True
    db.add(
        AuditLog(
            user_id=actor_id,
            action="biometric_enrolled",
            resource_type="student",
            resource_id=st.id,
            details=f"Generated {created_count} encrypted ArcFace embedding(s)",
        )
    )
    db.commit()

    return ReferenceUploadResponse(
        student_id=st.id,
        embeddings_created=created_count,
        message=f"Successfully enrolled {created_count} encrypted face embedding(s) for {st.full_name}.",
    )


def bulk_import_csv(
    db: Session,
    class_id: str,
    csv_bytes: bytes,
    actor_id: str,
) -> BulkImportResponse:
    if not db.get(Classroom, class_id):
        raise NotFoundError("Classroom")

    text = csv_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    created = 0
    skipped = 0
    errors: List[str] = []

    for idx, row in enumerate(reader, start=2):
        roll = (row.get("roll_number") or "").strip()
        name = (row.get("full_name") or "").strip()
        if not roll or not name:
            skipped += 1
            errors.append(f"Row {idx}: missing roll_number or full_name")
            continue

        exists = (
            db.query(Student)
            .filter(Student.class_id == class_id, Student.roll_number == roll)
            .first()
        )
        if exists:
            skipped += 1
            continue

        consent_raw = str(row.get("consent_obtained", "true")).strip().lower()
        consent = consent_raw in {"1", "true", "yes", "y"}
        db.add(
            Student(
                roll_number=roll,
                full_name=name,
                class_id=class_id,
                consent_obtained=consent,
            )
        )
        created += 1

    db.add(
        AuditLog(
            user_id=actor_id,
            action="students_bulk_imported",
            resource_type="classroom",
            resource_id=class_id,
            details=f"Imported {created} students, skipped {skipped}",
        )
    )
    db.commit()
    return BulkImportResponse(created=created, skipped=skipped, errors=errors[:20])


def get_student_attendance_history(
    db: Session, student_id: str
) -> List[StudentAttendanceHistoryItem]:
    if not db.get(Student, student_id):
        raise NotFoundError("Student")

    rows = (
        db.query(AttendanceRecord, AttendanceSession, Classroom)
        .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
        .join(Classroom, AttendanceSession.class_id == Classroom.id)
        .filter(AttendanceRecord.student_id == student_id)
        .order_by(AttendanceSession.capture_timestamp.desc())
        .all()
    )
    return [
        StudentAttendanceHistoryItem(
            session_id=sess.id,
            capture_timestamp=sess.capture_timestamp,
            class_name=cls.name,
            status=rec.status,
            match_score=rec.match_score,
            verification_method=rec.verification_method,
        )
        for rec, sess, cls in rows
    ]
