from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field

from app.schemas.classroom import ClassroomOut


class DetectionOverlayBox(BaseModel):
    track_id: int
    bbox: List[float]
    student_id: Optional[str] = None
    student_name: Optional[str] = None
    roll_number: Optional[str] = None
    detection_confidence: float
    similarity_score: Optional[float] = None
    face_quality_score: float
    status: str
    seat_label: Optional[str] = None
    seat_match: Optional[bool] = None


class UnknownFaceClusterOut(BaseModel):
    track_id: int
    detection_confidence: float
    face_quality_score: float
    best_candidate_name: Optional[str] = None
    best_candidate_similarity: Optional[float] = None
    bbox: List[float]
    crop_url: Optional[str] = None
    seat_observed: Optional[str] = None


class AttendanceRecordOut(BaseModel):
    id: str
    session_id: str
    student_id: str
    roll_number: str
    full_name: str
    status: str
    match_score: Optional[float] = None
    detection_confidence: Optional[float] = None
    face_quality_score: Optional[float] = None
    frame_observations: int = 0
    verification_method: str
    seat_expected: Optional[str] = None
    seat_observed: Optional[str] = None
    seat_consistent: Optional[bool] = None
    duplicate_warning: bool = False
    liveness_passed: Optional[bool] = None
    liveness_score: Optional[float] = None
    liveness_challenge: Optional[str] = None
    evidence_summary: Optional[str] = None
    face_crop_url: Optional[str] = None
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None


class AttendanceReviewRequest(BaseModel):
    status: str = Field(..., pattern="^(PRESENT|UNVERIFIED|ABSENT)$")


class AttendanceSessionSummaryOut(BaseModel):
    id: str
    class_id: str
    class_name: str
    teacher_id: str
    teacher_name: str
    capture_timestamp: datetime
    processing_status: str
    processing_progress: int
    processing_stage: Optional[str] = None
    error_message: Optional[str] = None
    approval_status: str
    total_students: int
    present_count: int
    unverified_count: int
    absent_count: int
    unknown_faces_count: int
    duplicate_warnings_count: int
    processing_duration_sec: Optional[float] = None


class AttendanceSessionDetailOut(AttendanceSessionSummaryOut):
    preview_frame_url: Optional[str] = None
    detections: List[DetectionOverlayBox] = Field(default_factory=list)
    records: List[AttendanceRecordOut] = Field(default_factory=list)
    unknown_faces: List[UnknownFaceClusterOut] = Field(default_factory=list)


class AttendanceTrendPoint(BaseModel):
    date: str
    present_rate: float
    present: int
    unverified: int
    absent: int


class DashboardMetricsOut(BaseModel):
    total_students: int
    present_today: int
    absent_confirmed_today: int
    unverified_today: int
    overall_attendance_percentage: float
    recent_sessions: List[AttendanceSessionSummaryOut]
    attendance_trends: List[AttendanceTrendPoint]
    classes_overview: List[ClassroomOut]


class StudentAttendanceStatOut(BaseModel):
    student_id: str
    roll_number: str
    full_name: str
    embedding_count: int = 0
    sessions_total: int = 0
    sessions_present: int = 0
    sessions_unverified: int = 0
    sessions_absent: int = 0
    attendance_percentage: float = 0.0
    latest_status: Optional[str] = None
    latest_verification_method: Optional[str] = None


class ClassAttendanceSummaryOut(BaseModel):
    class_id: str
    class_name: str
    academic_year: str
    total_students: int
    total_sessions: int
    overall_attendance_percentage: float
    present_today: int
    unverified_today: int
    absent_today: int
    latest_session: Optional[AttendanceSessionSummaryOut] = None
    students: List[StudentAttendanceStatOut] = Field(default_factory=list)
