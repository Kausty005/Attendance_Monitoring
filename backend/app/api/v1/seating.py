from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.classroom import SeatingConfigOut, SeatingUpdateRequest
from app.services import seating_service

router = APIRouter(prefix="/seating", tags=["Seating"])


@router.get("/{class_id}", response_model=SeatingConfigOut)
def get_seating(
    class_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> SeatingConfigOut:
    return seating_service.get_seating(db, class_id)


@router.put("/{class_id}", response_model=SeatingConfigOut)
def update_seating(
    class_id: str,
    payload: SeatingUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SeatingConfigOut:
    return seating_service.update_seating(
        db, class_id, payload, actor_id=current_user.id
    )
