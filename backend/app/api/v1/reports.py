from typing import List, Optional

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.attendance import (
    AttendanceSessionSummaryOut,
    ClassAttendanceSummaryOut,
    DashboardMetricsOut,
)
from app.services import reporting_service

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/dashboard", response_model=DashboardMetricsOut)
def get_dashboard(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> DashboardMetricsOut:
    return reporting_service.get_dashboard_metrics(db)


@router.get("/class-summary", response_model=ClassAttendanceSummaryOut)
def get_class_summary(
    class_id: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ClassAttendanceSummaryOut:
    return reporting_service.get_class_attendance_summary(db, class_id=class_id)


@router.get("/sessions", response_model=List[AttendanceSessionSummaryOut])
def get_sessions_history(
    class_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> List[AttendanceSessionSummaryOut]:
    return reporting_service.list_historical_sessions(
        db,
        class_id=class_id,
        start_date=start_date,
        end_date=end_date,
        search=search,
    )


@router.get("/attendance")
def export_attendance(
    format: str = "csv",
    class_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    content, media_type, filename = reporting_service.export_attendance_report(
        db,
        fmt=format,
        class_id=class_id,
        start_date=start_date,
        end_date=end_date,
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
