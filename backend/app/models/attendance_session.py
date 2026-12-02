from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, generate_uuid


class AttendanceSession(Base):
    __tablename__ = "attendance_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    class_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("classes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    teacher_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    capture_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    processing_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="queued", index=True
    )
    processing_progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    processing_stage: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    approval_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending_review", index=True
    )
    approved_by: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    video_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    preview_frame_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    detections_json: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSON, nullable=True
    )
    unknown_faces_json: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSON, nullable=True
    )
    unknown_faces_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_warnings_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    processing_duration_sec: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )

    classroom = relationship("Classroom", back_populates="attendance_sessions")
    teacher = relationship("User", foreign_keys=[teacher_id])
    records = relationship(
        "AttendanceRecord", back_populates="session", cascade="all, delete-orphan"
    )
