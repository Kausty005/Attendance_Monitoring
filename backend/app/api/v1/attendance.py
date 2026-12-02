from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_current_user_or_query_token
from app.database.session import get_db
from app.models import User
from app.schemas.attendance import (
    AttendanceRecordOut,
    AttendanceReviewRequest,
    AttendanceSessionDetailOut,
    AttendanceSessionSummaryOut,
)
from app.services import attendance_service
from app.storage.image_storage import ImageStorage

router = APIRouter(prefix="/attendance", tags=["Attendance"])


@router.get("/media/{relative_path:path}")
def get_session_media(
    relative_path: str,
    _: User = Depends(get_current_user_or_query_token),
):
    storage = ImageStorage()
    try:
        file_path = storage.resolve_safe_path(relative_path)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid media path."
        )
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Media file not found."
        )
    return FileResponse(file_path)


@router.get("/{session_id}", response_model=AttendanceSessionDetailOut)
def get_attendance_session(
    session_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> AttendanceSessionDetailOut:
    return attendance_service.get_session_detail(db, session_id)


@router.patch("/{record_id}/review", response_model=AttendanceRecordOut)
def review_attendance_record(
    record_id: str,
    payload: AttendanceReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AttendanceRecordOut:
    return attendance_service.review_attendance_record(
        db=db,
        record_id=record_id,
        new_status=payload.status,
        reviewer_id=current_user.id,
    )


@router.post("/{session_id}/approve", response_model=AttendanceSessionSummaryOut)
def approve_session(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AttendanceSessionSummaryOut:
    return attendance_service.approve_attendance_session(
        db=db,
        session_id=session_id,
        approver_id=current_user.id,
    )
