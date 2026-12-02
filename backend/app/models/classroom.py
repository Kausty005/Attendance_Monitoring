from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import JSON, DateTime, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, generate_uuid


class Classroom(Base):
    __tablename__ = "classes"
    __table_args__ = (
        UniqueConstraint("name", "academic_year", name="uq_class_name_year"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    academic_year: Mapped[str] = mapped_column(String(32), nullable=False)
    rows: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    columns: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    camera_calibration: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    students = relationship("Student", back_populates="classroom", cascade="all, delete-orphan")
    seating_assignments = relationship("Seating", back_populates="classroom", cascade="all, delete-orphan")
    attendance_sessions = relationship("AttendanceSession", back_populates="classroom", cascade="all, delete-orphan")
