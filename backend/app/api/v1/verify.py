from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.verify import (
    BiometricMetricsResponse,
    ChallengeCreateRequest,
    ChallengeResponse,
    VerificationLogItem,
    Verify1To1Response,
)
from app.services import verification_service

router = APIRouter(prefix="/verify", tags=["1:1 Biometric Verification"])


@router.post("/challenge", response_model=ChallengeResponse)
def issue_liveness_challenge(
    payload: ChallengeCreateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ChallengeResponse:
    return verification_service.create_challenge(db, payload)


@router.post("/1to1", response_model=Verify1To1Response)
async def verify_1to1_checkin(
    class_id: Optional[str] = Form(None),
    student_id: Optional[str] = Form(None),
    roll_number: Optional[str] = Form(None),
    challenge_id: Optional[str] = Form(None),
    challenge_type: Optional[str] = Form(None),
    session_id: Optional[str] = Form(None),
    mirrored: bool = Form(True),
    frames: Optional[List[UploadFile]] = File(None),
    video: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Verify1To1Response:
    frames_bytes: List[bytes] = []
    if frames:
        for f in frames:
            raw = await f.read()
            if raw:
                frames_bytes.append(raw)

    video_bytes: Optional[bytes] = None
    video_name = "checkin.webm"
    if video is not None:
        video_bytes = await video.read()
        video_name = video.filename or video_name

    return verification_service.verify_student_1to1(
        db=db,
        actor_id=current_user.id,
        class_id=class_id,
        student_id=student_id,
        roll_number=roll_number,
        challenge_id=challenge_id,
        challenge_type_override=challenge_type,
        session_id=session_id,
        mirrored=mirrored,
        frames_bytes=frames_bytes,
        video_bytes=video_bytes,
        video_filename=video_name,
    )


@router.get("/metrics", response_model=BiometricMetricsResponse)
def get_verification_metrics(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> BiometricMetricsResponse:
    return verification_service.get_biometric_metrics(db)


@router.get("/logs", response_model=List[VerificationLogItem])
def get_verification_logs(
    class_id: Optional[str] = None,
    limit: int = 30,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> List[VerificationLogItem]:
    return verification_service.list_verification_logs(db, class_id=class_id, limit=limit)
