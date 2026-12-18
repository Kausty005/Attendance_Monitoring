from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class ChallengeCreateRequest(BaseModel):
    student_id: Optional[str] = None
    class_id: Optional[str] = None
    mode: str = Field(default="active", pattern="^(active|passive)$")


class ChallengeResponse(BaseModel):
    challenge_id: str
    challenge_type: str
    instruction: str
    expires_at: datetime
    ttl_seconds: int


class Verify1To1Response(BaseModel):
    log_id: str
    session_id: Optional[str] = None
    student_id: str
    roll_number: str
    full_name: str
    decision: str
    verified: bool
    match_score: float
    max_template_score: float
    mean_template_score: float
    threshold_used: float
    target_fpr: float
    liveness_passed: bool
    liveness_score: float
    challenge_type: str
    liveness_details: Dict[str, Any] = Field(default_factory=dict)
    face_quality_score: float
    frames_analyzed: int
    valid_face_frames: int
    processing_ms: float
    attendance_marked: bool
    rejection_reason: Optional[str] = None


class VerificationLogItem(BaseModel):
    id: str
    student_id: str
    roll_number: str
    full_name: str
    class_id: str
    class_name: str
    session_id: Optional[str] = None
    decision: str
    verified: bool
    match_score: float
    threshold_used: float
    liveness_passed: bool
    liveness_score: float
    challenge_type: str
    face_quality_score: float
    frames_analyzed: int
    processing_ms: float
    rejection_reason: Optional[str] = None
    created_at: datetime


class BiometricMetricsResponse(BaseModel):
    total_attempts: int
    verified_count: int
    rejected_mismatch_count: int
    rejected_spoof_count: int
    rejected_quality_count: int
    spoof_block_rate: float
    avg_match_score_verified: Optional[float] = None
    avg_liveness_score: Optional[float] = None
    configured_threshold: float
    target_fpr: float
    calibration_report: Optional[Dict[str, Any]] = None
