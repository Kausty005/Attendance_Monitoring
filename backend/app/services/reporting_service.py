import csv
import io
from datetime import datetime, timezone
from typing import Dict, List, Optional

from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.models import (
    AttendanceRecord,
    AttendanceSession,
    Classroom,
    Student,
    User,
)
from app.schemas.attendance import (
    AttendanceSessionSummaryOut,
    AttendanceTrendPoint,
    DashboardMetricsOut,
)
from app.services.attendance_service import build_session_summary
from app.services.classroom_service import list_classes


def get_dashboard_metrics(db: Session) -> DashboardMetricsOut:
    total_students = (
        db.query(Student).filter(Student.status == "active").count()
    )

    today_start = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    today_records = (
        db.query(AttendanceRecord)
        .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
        .filter(AttendanceSession.capture_timestamp >= today_start)
        .all()
    )
    present_today = sum(1 for r in today_records if r.status == "PRESENT")
    absent_today = sum(1 for r in today_records if r.status == "ABSENT")
    unverified_today = sum(1 for r in today_records if r.status == "UNVERIFIED")

    all_records = db.query(AttendanceRecord).all()
    if all_records:
        total_present = sum(1 for r in all_records if r.status == "PRESENT")
        overall_pct = round((total_present / len(all_records)) * 100.0, 1)
    else:
        overall_pct = 0.0

    recent_sess_rows = (
        db.query(AttendanceSession)
        .order_by(AttendanceSession.capture_timestamp.desc())
        .limit(8)
        .all()
    )
    recent_sessions = [build_session_summary(db, s) for s in recent_sess_rows]

    # Build daily attendance trends
    sessions_asc = (
        db.query(AttendanceSession)
        .order_by(AttendanceSession.capture_timestamp.asc())
        .all()
    )
    by_day: Dict[str, Dict[str, int]] = {}
    for s in sessions_asc:
        day = s.capture_timestamp.strftime("%Y-%m-%d")
        bucket = by_day.setdefault(
            day, {"present": 0, "unverified": 0, "absent": 0}
        )
        recs = (
            db.query(AttendanceRecord)
            .filter(AttendanceRecord.session_id == s.id)
            .all()
        )
        for r in recs:
            if r.status == "PRESENT":
                bucket["present"] += 1
            elif r.status == "ABSENT":
                bucket["absent"] += 1
            else:
                bucket["unverified"] += 1

    trends: List[AttendanceTrendPoint] = []
    for day, counts in list(by_day.items())[-14:]:
        tot = counts["present"] + counts["unverified"] + counts["absent"]
        rate = round((counts["present"] / tot) * 100.0, 1) if tot > 0 else 0.0
        trends.append(
            AttendanceTrendPoint(
                date=day,
                present_rate=rate,
                present=counts["present"],
                unverified=counts["unverified"],
                absent=counts["absent"],
            )
        )

    return DashboardMetricsOut(
        total_students=total_students,
        present_today=present_today,
        absent_confirmed_today=absent_today,
        unverified_today=unverified_today,
        overall_attendance_percentage=overall_pct,
        recent_sessions=recent_sessions,
        attendance_trends=trends,
        classes_overview=list_classes(db),
    )


def list_historical_sessions(
    db: Session,
    class_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    search: Optional[str] = None,
) -> List[AttendanceSessionSummaryOut]:
    query = db.query(AttendanceSession)
    if class_id:
        query = query.filter(AttendanceSession.class_id == class_id)
    if start_date:
        dt = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
        query = query.filter(AttendanceSession.capture_timestamp >= dt)
    if end_date:
        dt = (
            datetime.fromisoformat(end_date)
            .replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
        )
        query = query.filter(AttendanceSession.capture_timestamp <= dt)

    sessions = query.order_by(AttendanceSession.capture_timestamp.desc()).all()
    summaries = [build_session_summary(db, s) for s in sessions]
    if search:
        q = search.lower()
        summaries = [
            s
            for s in summaries
            if q in s.class_name.lower() or q in s.teacher_name.lower()
        ]
    return summaries


def export_attendance_report(
    db: Session,
    fmt: str = "csv",
    class_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[bytes, str, str]:
    query = (
        db.query(AttendanceRecord, AttendanceSession, Classroom, Student, User)
        .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
        .join(Classroom, AttendanceSession.class_id == Classroom.id)
        .join(Student, AttendanceRecord.student_id == Student.id)
        .join(User, AttendanceSession.teacher_id == User.id)
    )
    if class_id:
        query = query.filter(AttendanceSession.class_id == class_id)
    if start_date:
        dt = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
        query = query.filter(AttendanceSession.capture_timestamp >= dt)
    if end_date:
        dt = (
            datetime.fromisoformat(end_date)
            .replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
        )
        query = query.filter(AttendanceSession.capture_timestamp <= dt)

    rows = query.order_by(
        AttendanceSession.capture_timestamp.desc(),
        Student.roll_number.asc(),
    ).all()

    headers = [
        "Session Timestamp",
        "Class",
        "Teacher",
        "Roll Number",
        "Student Name",
        "Status",
        "ArcFace Similarity",
        "Verification Method",
        "Approval Status",
    ]

    if fmt == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = "Attendance Report"
        ws.append(headers)
        for rec, sess, cls, st, teacher in rows:
            ws.append(
                [
                    sess.capture_timestamp.isoformat(),
                    cls.name,
                    teacher.name,
                    st.roll_number,
                    st.full_name,
                    rec.status,
                    round(rec.match_score, 4) if rec.match_score is not None else "",
                    rec.verification_method,
                    sess.approval_status,
                ]
            )
        buf = io.BytesIO()
        wb.save(buf)
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "attendai-report.xlsx",
        )

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(headers)
    for rec, sess, cls, st, teacher in rows:
        writer.writerow(
            [
                sess.capture_timestamp.isoformat(),
                cls.name,
                teacher.name,
                st.roll_number,
                st.full_name,
                rec.status,
                round(rec.match_score, 4) if rec.match_score is not None else "",
                rec.verification_method,
                sess.approval_status,
            ]
        )
    return out.getvalue().encode("utf-8"), "text/csv", "attendai-report.csv"
