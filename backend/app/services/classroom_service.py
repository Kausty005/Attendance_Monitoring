from typing import List
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, NotFoundError
from app.models import Classroom, Student
from app.schemas.classroom import ClassroomCreate, ClassroomOut


def list_classes(db: Session) -> List[ClassroomOut]:
    classes = db.query(Classroom).order_by(Classroom.name.asc()).all()
    results: List[ClassroomOut] = []
    for cls in classes:
        count = (
            db.query(Student)
            .filter(Student.class_id == cls.id, Student.status == "active")
            .count()
        )
        results.append(
            ClassroomOut(
                id=cls.id,
                name=cls.name,
                academic_year=cls.academic_year,
                rows=cls.rows,
                columns=cls.columns,
                camera_calibration=cls.camera_calibration,
                student_count=count,
            )
        )
    return results


def create_class(db: Session, payload: ClassroomCreate) -> ClassroomOut:
    existing = (
        db.query(Classroom)
        .filter(
            Classroom.name == payload.name,
            Classroom.academic_year == payload.academic_year,
        )
        .first()
    )
    if existing:
        raise BadRequestError(
            f"Class '{payload.name}' ({payload.academic_year}) already exists."
        )

    cls = Classroom(
        name=payload.name,
        academic_year=payload.academic_year,
        rows=payload.rows,
        columns=payload.columns,
        camera_calibration=payload.camera_calibration
        or {
            "roi": {"x": 0.05, "y": 0.1, "width": 0.9, "height": 0.85},
            "notes": "Default front podium perspective",
        },
    )
    db.add(cls)
    db.commit()
    db.refresh(cls)
    return ClassroomOut(
        id=cls.id,
        name=cls.name,
        academic_year=cls.academic_year,
        rows=cls.rows,
        columns=cls.columns,
        camera_calibration=cls.camera_calibration,
        student_count=0,
    )


def get_class_or_404(db: Session, class_id: str) -> Classroom:
    cls = db.get(Classroom, class_id)
    if not cls:
        raise NotFoundError("Classroom")
    return cls
