from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class StudentCreate(BaseModel):
    roll_number: str = Field(..., min_length=1, max_length=64)
    full_name: str = Field(..., min_length=2, max_length=150)
    class_id: str
    consent_obtained: bool = True


class StudentUpdate(BaseModel):
    roll_number: Optional[str] = Field(default=None, min_length=1, max_length=64)
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    class_id: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(active|inactive)$")
    consent_obtained: Optional[bool] = None


class StudentOut(BaseModel):
    id: str
    roll_number: str
    full_name: str
    class_id: str
    class_name: Optional[str] = None
    status: str
    consent_obtained: bool
    embedding_count: int = 0
    reference_image_count: int = 0
    created_at: datetime


class ReferenceUploadResponse(BaseModel):
    student_id: str
    embeddings_created: int
    message: str


class BulkImportResponse(BaseModel):
    created: int
    skipped: int
    errors: List[str] = Field(default_factory=list)


class StudentAttendanceHistoryItem(BaseModel):
    session_id: str
    capture_timestamp: datetime
    class_name: str
    status: str
    match_score: Optional[float] = None
    verification_method: str
