from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, generate_uuid


class Seating(Base):
    __tablename__ = "seating"
    __table_args__ = (
        UniqueConstraint(
            "class_id", "row_number", "seat_number", name="uq_class_seat_position"
        ),
        UniqueConstraint("student_id", name="uq_seating_student"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    student_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    class_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("classes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    seat_number: Mapped[int] = mapped_column(Integer, nullable=False)

    student = relationship("Student", back_populates="seating")
    classroom = relationship("Classroom", back_populates="seating_assignments")
