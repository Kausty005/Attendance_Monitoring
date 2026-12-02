from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.student import (
    BulkImportResponse,
    ReferenceUploadResponse,
    StudentAttendanceHistoryItem,
    StudentCreate,
    StudentOut,
    StudentUpdate,
)
from app.services import student_service

router = APIRouter(prefix="/students", tags=["Students"])


@router.get("", response_model=List[StudentOut])
def get_students(
    class_id: Optional[str] = None,
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> List[StudentOut]:
    return student_service.list_students(
        db, class_id=class_id, status=status_filter, search=search
    )


@router.post("", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def create_student(
    payload: StudentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StudentOut:
    return student_service.create_student(db, payload, actor_id=current_user.id)


@router.patch("/{student_id}", response_model=StudentOut)
def update_student(
    student_id: str,
    payload: StudentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StudentOut:
    return student_service.update_student(
        db, student_id, payload, actor_id=current_user.id
    )


@router.delete("/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_student(
    student_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    student_service.delete_student(db, student_id, actor_id=current_user.id)


@router.post("/{student_id}/reference-images", response_model=ReferenceUploadResponse)
async def upload_reference_images(
    student_id: str,
    consent_confirmed: bool = Form(True),
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReferenceUploadResponse:
    payload_files = []
    for f in files:
        content = await f.read()
        payload_files.append((f.filename or "photo.jpg", content))
    return student_service.enroll_reference_images(
        db=db,
        student_id=student_id,
        files_bytes=payload_files,
        consent_confirmed=consent_confirmed,
        actor_id=current_user.id,
    )


@router.post("/bulk-import", response_model=BulkImportResponse)
async def bulk_import(
    class_id: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BulkImportResponse:
    content = await file.read()
    return student_service.bulk_import_csv(
        db=db,
        class_id=class_id,
        csv_bytes=content,
        actor_id=current_user.id,
    )


@router.get(
    "/{student_id}/attendance-history",
    response_model=List[StudentAttendanceHistoryItem],
)
def get_student_history(
    student_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> List[StudentAttendanceHistoryItem]:
    return student_service.get_student_attendance_history(db, student_id)
