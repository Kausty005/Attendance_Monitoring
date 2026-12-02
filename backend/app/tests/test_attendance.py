from fastapi.testclient import TestClient

from app.database.session import SessionLocal
from app.models import AttendanceRecord, AttendanceSession, Classroom, Student, User


def test_review_and_approve_attendance_and_export(
    client: TestClient, teacher_token: str
):
    headers = {"Authorization": f"Bearer {teacher_token}"}

    # Create a session & record directly to verify review/approve/export APIs
    db = SessionLocal()
    try:
        teacher = db.query(User).filter(User.email == "teacher@attendai.edu").first()
        cls = Classroom(name="ECE-201 Signals", academic_year="2026-27", rows=5, columns=5)
        db.add(cls)
        db.flush()

        st = Student(
            roll_number="24EC010",
            full_name="Ananya Iyer",
            class_id=cls.id,
            consent_obtained=True,
        )
        db.add(st)
        db.flush()

        sess = AttendanceSession(
            class_id=cls.id,
            teacher_id=teacher.id,
            processing_status="completed",
            processing_progress=100,
            approval_status="pending_review",
        )
        db.add(sess)
        db.flush()

        rec = AttendanceRecord(
            session_id=sess.id,
            student_id=st.id,
            status="UNVERIFIED",
            verification_method="not_observed",
        )
        db.add(rec)
        db.commit()
        session_id = sess.id
        record_id = rec.id
    finally:
        db.close()

    # Teacher reviews record to ABSENT
    rev = client.patch(
        f"/api/v1/attendance/{record_id}/review",
        headers=headers,
        json={"status": "ABSENT"},
    )
    assert rev.status_code == 200
    assert rev.json()["status"] == "ABSENT"

    # Teacher approves session
    app_res = client.post(
        f"/api/v1/attendance/{session_id}/approve",
        headers=headers,
    )
    assert app_res.status_code == 200
    assert app_res.json()["approval_status"] == "approved"

    # Export CSV & XLSX
    csv_res = client.get("/api/v1/reports/attendance?format=csv", headers=headers)
    assert csv_res.status_code == 200
    assert "Ananya Iyer" in csv_res.text

    xlsx_res = client.get("/api/v1/reports/attendance?format=xlsx", headers=headers)
    assert xlsx_res.status_code == 200
    assert len(xlsx_res.content) > 100
