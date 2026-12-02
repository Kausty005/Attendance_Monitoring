from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ClassroomCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    academic_year: str = Field(..., min_length=4, max_length=32)
    rows: int = Field(default=10, ge=1, le=25)
    columns: int = Field(default=10, ge=1, le=25)
    camera_calibration: Optional[Dict[str, Any]] = None


class ClassroomOut(BaseModel):
    id: str
    name: str
    academic_year: str
    rows: int
    columns: int
    camera_calibration: Optional[Dict[str, Any]] = None
    student_count: int = 0


class SeatAssignmentIn(BaseModel):
    student_id: str
    row_number: int = Field(..., ge=1, le=25)
    seat_number: int = Field(..., ge=1, le=25)


class SeatAssignmentOut(BaseModel):
    id: Optional[str] = None
    student_id: Optional[str] = None
    student_name: Optional[str] = None
    roll_number: Optional[str] = None
    row_number: int
    seat_number: int


class SeatingUpdateRequest(BaseModel):
    rows: int = Field(..., ge=1, le=25)
    columns: int = Field(..., ge=1, le=25)
    camera_calibration: Optional[Dict[str, Any]] = None
    seats: List[SeatAssignmentIn] = Field(default_factory=list)


class SeatingConfigOut(BaseModel):
    class_id: str
    class_name: str
    rows: int
    columns: int
    camera_calibration: Optional[Dict[str, Any]] = None
    seats: List[SeatAssignmentOut]
