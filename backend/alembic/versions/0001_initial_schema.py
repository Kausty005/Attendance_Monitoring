"""Initial AttendAI schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-01
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table(
        "classes",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("academic_year", sa.String(32), nullable=False),
        sa.Column("rows", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("columns", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("camera_calibration", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("name", "academic_year", name="uq_class_name_year"),
    )

    op.create_table(
        "students",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("roll_number", sa.String(64), nullable=False),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("class_id", sa.String(36), sa.ForeignKey("classes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("consent_obtained", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("reference_image_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("class_id", "roll_number", name="uq_student_class_roll"),
    )
    op.create_index("ix_students_class_id", "students", ["class_id"])

    op.create_table(
        "face_embeddings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("student_id", sa.String(36), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column("encrypted_embedding", sa.LargeBinary(), nullable=False),
        sa.Column("model_version", sa.String(64), nullable=False),
        sa.Column("quality_score", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_face_embeddings_student_id", "face_embeddings", ["student_id"])

    op.create_table(
        "seating",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("student_id", sa.String(36), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column("class_id", sa.String(36), sa.ForeignKey("classes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("seat_number", sa.Integer(), nullable=False),
        sa.UniqueConstraint("class_id", "row_number", "seat_number", name="uq_class_seat_position"),
        sa.UniqueConstraint("student_id", name="uq_seating_student"),
    )

    op.create_table(
        "attendance_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("class_id", sa.String(36), sa.ForeignKey("classes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("teacher_id", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("capture_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processing_status", sa.String(24), nullable=False),
        sa.Column("processing_progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("processing_stage", sa.String(200), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("approval_status", sa.String(24), nullable=False),
        sa.Column("approved_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("video_path", sa.String(500), nullable=True),
        sa.Column("preview_frame_path", sa.String(500), nullable=True),
        sa.Column("detections_json", sa.JSON(), nullable=True),
        sa.Column("unknown_faces_json", sa.JSON(), nullable=True),
        sa.Column("unknown_faces_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicate_warnings_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("processing_duration_sec", sa.Float(), nullable=True),
    )

    op.create_table(
        "attendance_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("session_id", sa.String(36), sa.ForeignKey("attendance_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("student_id", sa.String(36), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("match_score", sa.Float(), nullable=True),
        sa.Column("detection_confidence", sa.Float(), nullable=True),
        sa.Column("face_quality_score", sa.Float(), nullable=True),
        sa.Column("frame_observations", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("verification_method", sa.String(64), nullable=False),
        sa.Column("seat_expected", sa.String(24), nullable=True),
        sa.Column("seat_observed", sa.String(24), nullable=True),
        sa.Column("seat_consistent", sa.Boolean(), nullable=True),
        sa.Column("duplicate_warning", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("evidence_summary", sa.Text(), nullable=True),
        sa.Column("face_crop_path", sa.String(500), nullable=True),
        sa.Column("reviewed_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("session_id", "student_id", name="uq_session_student"),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(120), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=True),
        sa.Column("resource_id", sa.String(64), nullable=True),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("attendance_records")
    op.drop_table("attendance_sessions")
    op.drop_table("seating")
    op.drop_table("face_embeddings")
    op.drop_table("students")
    op.drop_table("classes")
    op.drop_table("users")
