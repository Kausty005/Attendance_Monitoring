from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, NotFoundError
from app.models import AuditLog, Classroom, Seating, Student
from app.schemas.classroom import (
    SeatAssignmentOut,
    SeatingConfigOut,
    SeatingUpdateRequest,
)


def get_seating(db: Session, class_id: str) -> SeatingConfigOut:
    cls = db.get(Classroom, class_id)
    if not cls:
        raise NotFoundError("Classroom")

    rows = (
        db.query(Seating, Student)
        .join(Student, Seating.student_id == Student.id)
        .filter(Seating.class_id == class_id)
        .all()
    )
    seats = [
        SeatAssignmentOut(
            id=seating.id,
            student_id=student.id,
            student_name=student.full_name,
            roll_number=student.roll_number,
            row_number=seating.row_number,
            seat_number=seating.seat_number,
        )
        for seating, student in rows
    ]
    return SeatingConfigOut(
        class_id=cls.id,
        class_name=cls.name,
        rows=cls.rows,
        columns=cls.columns,
        camera_calibration=cls.camera_calibration,
        seats=seats,
    )


def update_seating(
    db: Session,
    class_id: str,
    payload: SeatingUpdateRequest,
    actor_id: str,
) -> SeatingConfigOut:
    cls = db.get(Classroom, class_id)
    if not cls:
        raise NotFoundError("Classroom")

    cls.rows = payload.rows
    cls.columns = payload.columns
    if payload.camera_calibration is not None:
        cls.camera_calibration = payload.camera_calibration

    # Validate no duplicate seat positions or student assignments
    seen_positions = set()
    seen_students = set()
    for item in payload.seats:
        pos = (item.row_number, item.seat_number)
        if pos in seen_positions:
            raise BadRequestError(f"Duplicate seat position R{pos[0]}-C{pos[1]}.")
        if item.student_id in seen_students:
            raise BadRequestError("A student cannot be assigned to multiple seats.")
        seen_positions.add(pos)
        seen_students.add(item.student_id)

    db.query(Seating).filter(Seating.class_id == class_id).delete()
    for item in payload.seats:
        db.add(
            Seating(
                class_id=class_id,
                student_id=item.student_id,
                row_number=item.row_number,
                seat_number=item.seat_number,
            )
        )

    db.add(
        AuditLog(
            user_id=actor_id,
            action="seating_updated",
            resource_type="classroom",
            resource_id=class_id,
            details=f"Updated {payload.rows}x{payload.columns} seating ({len(payload.seats)} assigned)",
        )
    )
    db.commit()
    return get_seating(db, class_id)
