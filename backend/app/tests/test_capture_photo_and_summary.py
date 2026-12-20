import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.database.session import SessionLocal
from app.models import Classroom, FaceEmbedding, Student
from app.storage.embedding_storage import encrypt_embedding
from app.vision.face_detector import DetectedFace, FaceDetector
from app.vision.face_recognizer import FaceRecognizer
from app.vision.verifier_1to1 import Verification1To1Result, Verifier1To1


def _unit_vec(seed: int, dim: int = 512) -> np.ndarray:
    rng = np.random.default_rng(seed)
    v = rng.normal(size=dim).astype(np.float32)
    return v / np.linalg.norm(v)


def test_teacher_classroom_photo_then_student_individual_1to1_and_summary(
    client: TestClient, teacher_token: str, monkeypatch
):
    headers = {"Authorization": f"Bearer {teacher_token}"}
    vec_s1 = _unit_vec(101)
    vec_s2 = _unit_vec(202)

    db = SessionLocal()
    try:
        cls = Classroom(name="CS-501 Hybrid", academic_year="2026-27", rows=4, columns=4)
        db.add(cls)
        db.flush()

        s1 = Student(
            roll_number="24CS001",
            full_name="Aarav Kulkarni",
            class_id=cls.id,
            consent_obtained=True,
            reference_image_count=1,
        )
        s2 = Student(
            roll_number="24CS002",
            full_name="Meera Joshi",
            class_id=cls.id,
            consent_obtained=True,
            reference_image_count=1,
        )
        db.add_all([s1, s2])
        db.flush()

        db.add_all(
            [
                FaceEmbedding(
                    student_id=s1.id,
                    encrypted_embedding=encrypt_embedding(vec_s1),
                    model_version="buffalo_l",
                    quality_score=0.92,
                ),
                FaceEmbedding(
                    student_id=s2.id,
                    encrypted_embedding=encrypt_embedding(vec_s2),
                    model_version="buffalo_l",
                    quality_score=0.92,
                ),
            ]
        )
        db.commit()
        class_id, s1_id, s2_id = cls.id, s1.id, s2.id
    finally:
        db.close()

    # Mock FaceDetector so classroom photo identifies ONLY student 1 (Aarav); Meera is not visible
    def fake_detect_faces(self, image_bgr, **kwargs):
        return [
            DetectedFace(
                bbox=(40.0, 40.0, 140.0, 160.0),
                bbox_norm=(0.15, 0.15, 0.55, 0.65),
                landmarks=None,
                det_score=0.97,
                quality_score=0.90,
                embedding=vec_s1,
                crop_bgr=image_bgr[40:160, 40:140].copy(),
            )
        ]

    monkeypatch.setattr(FaceDetector, "detect_faces", fake_detect_faces)
    monkeypatch.setattr(
        FaceRecognizer, "extract_embedding", lambda self, frame, face: face.embedding
    )

    _, buf = cv2.imencode(".jpg", np.full((240, 240, 3), 180, dtype=np.uint8))
    photo_res = client.post(
        "/api/v1/capture/photo",
        headers=headers,
        data={"class_id": class_id},
        files=[("photos", ("classroom.jpg", buf.tobytes(), "image/jpeg"))],
    )
    assert photo_res.status_code == 201
    detail = photo_res.json()
    session_id = detail["id"]
    assert detail["present_count"] == 1
    assert detail["unverified_count"] == 1
    by_sid = {r["student_id"]: r for r in detail["records"]}
    assert by_sid[s1_id]["status"] == "PRESENT"
    assert by_sid[s2_id]["status"] == "UNVERIFIED"

    # Student account login works for individual check-in mode
    stu_login = client.post(
        "/api/v1/auth/login",
        json={"email": "student@attendai.edu", "password": "Student@12345"},
    )
    assert stu_login.status_code == 200
    assert stu_login.json()["user"]["role"] == "student"
    stu_headers = {"Authorization": f"Bearer {stu_login.json()['access_token']}"}

    # Remaining student (Meera) verifies individually via 1:1 front camera into that session
    chal = client.post(
        "/api/v1/verify/challenge",
        headers=stu_headers,
        json={"student_id": s2_id, "class_id": class_id, "mode": "active"},
    ).json()

    monkeypatch.setattr(
        Verifier1To1,
        "verify_frames",
        lambda self, frames_bgr, enrolled_embeddings, challenge_type="passive", mirrored=True, **kwargs: Verification1To1Result(
            decision="VERIFIED",
            verified=True,
            match_score=0.84,
            max_template_score=0.84,
            mean_template_score=0.84,
            threshold_used=0.45,
            target_fpr=0.005,
            liveness_passed=True,
            liveness_score=0.88,
            liveness_details={"frame_count": len(frames_bgr)},
            face_quality_score=0.90,
            frames_analyzed=len(frames_bgr),
            valid_face_frames=len(frames_bgr),
            rejection_reason=None,
        ),
    )

    frames = [("frames", (f"f{i}.jpg", buf.tobytes(), "image/jpeg")) for i in range(4)]
    v_res = client.post(
        "/api/v1/verify/1to1",
        headers=stu_headers,
        data={
            "class_id": class_id,
            "student_id": s2_id,
            "challenge_id": chal["challenge_id"],
            "session_id": session_id,
        },
        files=frames,
    )
    assert v_res.status_code == 200
    assert v_res.json()["verified"] is True
    assert v_res.json()["session_id"] == session_id

    # Class summary dashboard now reflects 2/2 present (100%)
    summary_res = client.get(
        f"/api/v1/reports/class-summary?class_id={class_id}",
        headers=headers,
    )
    assert summary_res.status_code == 200
    summary = summary_res.json()
    assert summary["total_students"] == 2
    assert summary["total_sessions"] == 1
    assert summary["present_today"] == 2
    assert summary["unverified_today"] == 0
    assert summary["overall_attendance_percentage"] == 100.0
    assert len(summary["students"]) == 2
    assert all(st["attendance_percentage"] == 100.0 for st in summary["students"])
