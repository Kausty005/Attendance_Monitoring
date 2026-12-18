from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, generate_uuid


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("session_id", "student_id", name="uq_session_student"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("attendance_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="UNVERIFIED", index=True
    )
    match_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    detection_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    face_quality_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    frame_observations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    verification_method: Mapped[str] = mapped_column(
        String(64), nullable=False, default="ai_pending"
    )
    seat_expected: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    seat_observed: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    seat_consistent: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    duplicate_warning: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    liveness_passed: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    liveness_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    liveness_challenge: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    evidence_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    face_crop_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    reviewed_by: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    session = relationship("AttendanceSession", back_populates="records")
    student = relationship("Student", back_populates="attendance_records")
