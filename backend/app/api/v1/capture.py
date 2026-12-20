from typing import List

import cv2
import numpy as np
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.exceptions import BadRequestError, NotFoundError
from app.database.session import get_db
from app.models import AttendanceSession, AuditLog, Classroom, User
from app.schemas.attendance import (
    AttendanceSessionDetailOut,
    AttendanceSessionSummaryOut,
)
from app.schemas.capture import CaptureUploadResponse
from app.services.attendance_service import build_session_summary, get_session_detail
from app.storage.video_storage import VideoStorage
from app.workers.capture_tasks import (
    process_capture_session_task,
    run_capture_pipeline,
    run_classroom_photo_pipeline,
)

router = APIRouter(prefix="/capture", tags=["Capture"])


@router.post(
    "/upload",
    response_model=CaptureUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_capture_video(
    background_tasks: BackgroundTasks,
    class_id: str = Form(...),
    video: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CaptureUploadResponse:
    classroom = db.get(Classroom, class_id)
    if not classroom:
        raise NotFoundError("Classroom")

    content = await video.read()
    video_storage = VideoStorage()
    saved_path = video_storage.save_upload(video.filename or "capture.webm", content)

    sess = AttendanceSession(
        class_id=class_id,
        teacher_id=current_user.id,
        processing_status="queued",
        processing_progress=5,
        processing_stage="Video uploaded; queued for AI recognition...",
        video_path=str(saved_path),
    )
    db.add(sess)
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="capture_uploaded",
            resource_type="attendance_session",
            resource_id=sess.id,
            details=f"Uploaded classroom video for class {classroom.name}",
        )
    )
    db.commit()
    db.refresh(sess)

    settings = get_settings()
    if settings.CELERY_EAGER:
        background_tasks.add_task(run_capture_pipeline, sess.id)
    else:
        process_capture_session_task.delay(sess.id)

    return CaptureUploadResponse(
        session_id=sess.id,
        processing_status=sess.processing_status,
        message="Classroom video uploaded and queued for AI recognition.",
    )


@router.post(
    "/photo",
    response_model=AttendanceSessionDetailOut,
    status_code=status.HTTP_201_CREATED,
)
async def capture_classroom_photo(
    class_id: str = Form(...),
    photos: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AttendanceSessionDetailOut:
    """
    Teacher classroom photo check-in:
    Identifies all recognizable faces in the uploaded classroom photo(s),
    marks them PRESENT immediately, and leaves remaining enrolled students
    as UNVERIFIED so they can mark attendance individually via 1:1 front-camera scan.
    """
    classroom = db.get(Classroom, class_id)
    if not classroom:
        raise NotFoundError("Classroom")

    images_bgr: List[np.ndarray] = []
    for photo in photos:
        raw = await photo.read()
        if not raw:
            continue
        arr = np.frombuffer(raw, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is not None and img.size > 0:
            images_bgr.append(img)

    if not images_bgr:
        raise BadRequestError("No valid classroom photo(s) uploaded.")

    sess = AttendanceSession(
        class_id=class_id,
        teacher_id=current_user.id,
        processing_status="processing",
        processing_progress=10,
        processing_stage="Analyzing teacher classroom photo...",
    )
    db.add(sess)
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="capture_photo_submitted",
            resource_type="attendance_session",
            resource_id=sess.id,
            details=f"Teacher captured {len(images_bgr)} classroom photo(s) for {classroom.name}",
        )
    )
    db.commit()
    db.refresh(sess)

    run_classroom_photo_pipeline(sess.id, images_bgr)
    db.expire_all()
    return get_session_detail(db, sess.id)


@router.get("/{session_id}/status", response_model=AttendanceSessionSummaryOut)
def get_capture_status(
    session_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> AttendanceSessionSummaryOut:
    sess = db.get(AttendanceSession, session_id)
    if not sess:
        raise NotFoundError("AttendanceSession")
    return build_session_summary(db, sess)
