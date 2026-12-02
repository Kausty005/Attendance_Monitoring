from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.classroom import ClassroomCreate, ClassroomOut
from app.services import classroom_service

router = APIRouter(prefix="/classes", tags=["Classes"])


@router.get("", response_model=List[ClassroomOut])
def get_classes(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> List[ClassroomOut]:
    return classroom_service.list_classes(db)


@router.post("", response_model=ClassroomOut, status_code=status.HTTP_201_CREATED)
def create_class(
    payload: ClassroomCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ClassroomOut:
    return classroom_service.create_class(db, payload)
