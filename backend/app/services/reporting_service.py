import csv
import io
from datetime import datetime, timezone
from typing import Dict, List, Optional

from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models import (
    AttendanceRecord,
    AttendanceSession,
    Classroom,
    FaceEmbedding,
    Student,
    User,
)
from app.schemas.attendance import (
    AttendanceSessionSummaryOut,
    AttendanceTrendPoint,
    ClassAttendanceSummaryOut,
    DashboardMetricsOut,
    StudentAttendanceStatOut,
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


def get_class_attendance_summary(
    db: Session, class_id: Optional[str] = None
) -> ClassAttendanceSummaryOut:
    classroom: Optional[Classroom] = None
    if class_id:
        classroom = db.get(Classroom, class_id)
    else:
        classroom = db.query(Classroom).order_by(Classroom.created_at.asc()).first()

    if not classroom:
        raise NotFoundError("Classroom")

    students = (
        db.query(Student)
        .filter(Student.class_id == classroom.id, Student.status == "active")
        .order_by(Student.roll_number.asc())
        .all()
    )
    sessions = (
        db.query(AttendanceSession)
        .filter(AttendanceSession.class_id == classroom.id)
        .order_by(AttendanceSession.capture_timestamp.desc())
        .all()
    )
    session_ids = [s.id for s in sessions]
    latest_session = build_session_summary(db, sessions[0]) if sessions else None

    today_start = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    today_session_ids = {
        s.id for s in sessions if s.capture_timestamp.replace(tzinfo=timezone.utc) >= today_start
    }

    records_by_student: Dict[str, List[AttendanceRecord]] = {}
    all_records: List[AttendanceRecord] = []
    if session_ids:
        all_records = (
            db.query(AttendanceRecord)
            .filter(AttendanceRecord.session_id.in_(session_ids))
            .all()
        )
        sess_order = {sid: idx for idx, sid in enumerate(session_ids)}
        all_records.sort(key=lambda r: sess_order.get(r.session_id, 999999))
        for r in all_records:
            records_by_student.setdefault(r.student_id, []).append(r)

    today_records = [r for r in all_records if r.session_id in today_session_ids]
    present_today = sum(1 for r in today_records if r.status == "PRESENT")
    unverified_today = sum(1 for r in today_records if r.status == "UNVERIFIED")
    absent_today = sum(1 for r in today_records if r.status == "ABSENT")

    if all_records:
        total_present = sum(1 for r in all_records if r.status == "PRESENT")
        overall_pct = round((total_present / len(all_records)) * 100.0, 1)
    else:
        overall_pct = 0.0

    emb_counts: Dict[str, int] = {}
    if students:
        sids = [st.id for st in students]
        for fe in db.query(FaceEmbedding).filter(FaceEmbedding.student_id.in_(sids)).all():
            emb_counts[fe.student_id] = emb_counts.get(fe.student_id, 0) + 1

    student_stats: List[StudentAttendanceStatOut] = []
    for st in students:
        recs = records_by_student.get(st.id, [])
        tot = len(recs)
        pres = sum(1 for r in recs if r.status == "PRESENT")
        unv = sum(1 for r in recs if r.status == "UNVERIFIED")
        abs_cnt = sum(1 for r in recs if r.status == "ABSENT")
        pct = round((pres / tot) * 100.0, 1) if tot > 0 else 0.0
        latest_rec = recs[0] if recs else None
        student_stats.append(
            StudentAttendanceStatOut(
                student_id=st.id,
                roll_number=st.roll_number,
                full_name=st.full_name,
                embedding_count=emb_counts.get(st.id, 0),
                sessions_total=tot,
                sessions_present=pres,
                sessions_unverified=unv,
                sessions_absent=abs_cnt,
                attendance_percentage=pct,
                latest_status=latest_rec.status if latest_rec else None,
                latest_verification_method=(
                    latest_rec.verification_method if latest_rec else None
                ),
            )
        )

    return ClassAttendanceSummaryOut(
        class_id=classroom.id,
        class_name=classroom.name,
        academic_year=classroom.academic_year,
        total_students=len(students),
        total_sessions=len(sessions),
        overall_attendance_percentage=overall_pct,
        present_today=present_today,
        unverified_today=unverified_today,
        absent_today=absent_today,
        latest_session=latest_session,
        students=student_stats,
    )
