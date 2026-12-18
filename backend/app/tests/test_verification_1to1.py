import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.database.session import SessionLocal
from app.models import AttendanceRecord, AttendanceSession, Classroom, FaceEmbedding, Student, User
from app.services import verification_service
from app.storage.embedding_storage import encrypt_embedding
from app.vision.face_detector import DetectedFace
from app.vision.liveness_detector import LivenessDetector, LivenessFrameSample
from app.vision.verifier_1to1 import ProbeObservation, Verifier1To1


def _unit_vec(seed: int, dim: int = 512) -> np.ndarray:
    rng = np.random.default_rng(seed)
    v = rng.normal(size=dim).astype(np.float32)
    return v / np.linalg.norm(v)


def _make_live_face_sequence(
    n_frames: int = 6,
    challenge: str = "passive",
) -> list[LivenessFrameSample]:
    """
    Create a realistic synthetic live multi-frame sequence with skin-toned
    chrominance, micro-texture, natural inter-frame variation, and optional
    active challenge motion (turn_left, turn_right, nod, blink).
    """
    rng = np.random.default_rng(123)
    samples: list[LivenessFrameSample] = []

    for i in range(n_frames):
        frame = np.full((320, 320, 3), 210, dtype=np.uint8)
        # Subtle background noise
        bg_noise = rng.integers(-6, 7, size=(320, 320, 3), dtype=np.int16)
        frame = np.clip(frame.astype(np.int16) + bg_noise, 0, 255).astype(np.uint8)

        # Skin-toned face oval (BGR around ~(135, 165, 205) -> valid YCrCb skin chrominance)
        cx = 160 + int(i * 1.5)
        cy = 160
        if challenge == "nod":
            cy = 160 + (18 if i in (2, 3) else 0)

        cv2.ellipse(frame, (cx, cy), (65, 85), 0, 0, 360, (132, 162, 205), -1)
        # Natural skin pore/edge texture inside face oval
        tex = rng.integers(-18, 19, size=(170, 130, 3), dtype=np.int16)
        y1, y2 = cy - 85, cy + 85
        x1, x2 = cx - 65, cx + 65
        frame[y1:y2, x1:x2] = np.clip(
            frame[y1:y2, x1:x2].astype(np.int16) + tex, 0, 255
        ).astype(np.uint8)

        # Eyes & mouth features for realistic gradients
        le = np.array([cx - 26.0, cy - 18.0], dtype=np.float32)
        re = np.array([cx + 26.0, cy - 18.0], dtype=np.float32)
        nose_x = float(cx)
        nose_y = float(cy + 6.0)
        if challenge == "turn_left":
            nose_x -= 7.5 if i >= n_frames // 2 else 0.0
        elif challenge == "turn_right":
            nose_x += 7.5 if i >= n_frames // 2 else 0.0
        elif challenge == "nod":
            nose_y += 10.0 if i in (2, 3) else -2.0

        nose = np.array([nose_x, nose_y], dtype=np.float32)
        lm = np.array([cx - 20.0, cy + 38.0], dtype=np.float32)
        rm = np.array([cx + 20.0, cy + 38.0], dtype=np.float32)

        # Draw eyes (closed on middle frame for blink)
        is_blink_frame = challenge == "blink" and i == n_frames // 2
        for ex, ey in (le, re):
            if is_blink_frame:
                cv2.line(
                    frame,
                    (int(ex - 9), int(ey)),
                    (int(ex + 9), int(ey)),
                    (90, 95, 110),
                    1,
                )
            else:
                cv2.circle(frame, (int(ex), int(ey)), 8, (245, 245, 245), -1)
                cv2.circle(frame, (int(ex), int(ey)), 4, (25, 25, 30), -1)

        cv2.line(
            frame,
            (int(lm[0]), int(lm[1])),
            (int(rm[0]), int(rm[1])),
            (75, 75, 140),
            3,
        )

        crop = frame[y1:y2, x1:x2].copy()
        landmarks = np.vstack([le, re, nose, lm, rm])
        samples.append(
            LivenessFrameSample(
                frame_bgr=frame,
                face_crop_bgr=crop,
                bbox=(float(x1), float(y1), float(x2), float(y2)),
                landmarks=landmarks,
                det_score=0.96,
            )
        )

    return samples


def test_liveness_rejects_static_image_spoof():
    live_seq = _make_live_face_sequence(n_frames=5, challenge="passive")
    # Repeat the exact same frame 5 times (photo/image injection)
    frozen_seq = [live_seq[0] for _ in range(5)]

    detector = LivenessDetector(min_score=0.50)
    res = detector.evaluate(frozen_seq, challenge_type="passive")
    assert res.passed is False
    assert res.rejection_reason is not None
    assert "Static" in res.rejection_reason


def test_liveness_active_challenges_pass_and_reject_mismatch():
    detector = LivenessDetector(min_score=0.50)

    for chal in ("turn_left", "turn_right", "nod", "blink"):
        seq = _make_live_face_sequence(n_frames=6, challenge=chal)
        ok_res = detector.evaluate(seq, challenge_type=chal, mirrored=True)
        assert ok_res.passed is True, f"Expected {chal} to pass, got: {ok_res}"

    # Passive sequence should fail an active turn_left challenge
    passive_seq = _make_live_face_sequence(n_frames=6, challenge="passive")
    fail_res = detector.evaluate(passive_seq, challenge_type="turn_left", mirrored=True)
    assert fail_res.passed is False
    assert fail_res.challenge_passed is False


def test_liveness_detects_phone_screen_bezel_spoof():
    seq = _make_live_face_sequence(n_frames=5, challenge="passive")
    # Draw strong rectangular black phone/paper frame around every face
    bordered = []
    for s in seq:
        img = s.frame_bgr.copy()
        x1, y1, x2, y2 = [int(v) for v in s.bbox]
        cv2.rectangle(img, (x1 - 22, y1 - 22), (x2 + 22, y2 + 22), (10, 10, 10), 4)
        bordered.append(
            LivenessFrameSample(
                frame_bgr=img,
                face_crop_bgr=s.face_crop_bgr,
                bbox=s.bbox,
                landmarks=s.landmarks,
                det_score=s.det_score,
            )
        )

    detector = LivenessDetector(min_score=0.50)
    res = detector.evaluate(bordered, challenge_type="passive")
    assert res.checks["border_score"] < 0.40
    assert res.passed is False


def test_verifier_1to1_accepts_genuine_and_rejects_impostor():
    enrolled = [_unit_vec(11)]
    impostor_vec = _unit_vec(99)

    seq = _make_live_face_sequence(n_frames=5, challenge="turn_right")

    def to_obs(vec: np.ndarray) -> list[ProbeObservation]:
        out = []
        for idx, s in enumerate(seq):
            # Slight realistic intra-person jitter
            noisy = vec + np.random.default_rng(idx + 500).normal(0, 0.015, size=512).astype(np.float32)
            noisy /= np.linalg.norm(noisy)
            det_face = DetectedFace(
                bbox=s.bbox,
                bbox_norm=(0.3, 0.25, 0.7, 0.8),
                landmarks=s.landmarks,
                det_score=0.95,
                quality_score=0.88,
                embedding=noisy,
                crop_bgr=s.face_crop_bgr,
            )
            out.append(ProbeObservation(frame_bgr=s.frame_bgr, face=det_face, embedding=noisy))
        return out

    verifier = Verifier1To1(threshold=0.45, liveness_min_score=0.50, min_frames=3)

    genuine_res = verifier.verify_observations(
        observations=to_obs(enrolled[0]),
        enrolled_embeddings=enrolled,
        challenge_type="turn_right",
        mirrored=True,
    )
    assert genuine_res.verified is True
    assert genuine_res.decision == "VERIFIED"
    assert genuine_res.match_score > 0.90
    assert genuine_res.liveness_passed is True

    impostor_res = verifier.verify_observations(
        observations=to_obs(impostor_vec),
        enrolled_embeddings=enrolled,
        challenge_type="turn_right",
        mirrored=True,
    )
    assert impostor_res.verified is False
    assert impostor_res.decision == "REJECTED_MISMATCH"
    assert impostor_res.match_score < 0.45


def test_verify_1to1_api_end_to_end_and_replay_protection(
    client: TestClient, teacher_token: str, monkeypatch
):
    headers = {"Authorization": f"Bearer {teacher_token}"}
    enrolled_vec = _unit_vec(77)

    db = SessionLocal()
    try:
        cls = Classroom(name="CS-401 Biometrics", academic_year="2026-27", rows=4, columns=4)
        db.add(cls)
        db.flush()

        st = Student(
            roll_number="24CS101",
            full_name="Rohan Deshmukh",
            class_id=cls.id,
            consent_obtained=True,
            reference_image_count=1,
        )
        db.add(st)
        db.flush()

        db.add(
            FaceEmbedding(
                student_id=st.id,
                encrypted_embedding=encrypt_embedding(enrolled_vec),
                model_version="buffalo_l",
                quality_score=0.92,
            )
        )
        db.commit()
        class_id = cls.id
        student_id = st.id
    finally:
        db.close()

    # 1. Request active liveness challenge
    chal_res = client.post(
        "/api/v1/verify/challenge",
        headers=headers,
        json={"student_id": student_id, "class_id": class_id, "mode": "active"},
    )
    assert chal_res.status_code == 200
    chal_data = chal_res.json()
    challenge_id = chal_data["challenge_id"]
    challenge_type = chal_data["challenge_type"]

    # 2. Stub Verifier1To1.verify_frames to simulate live genuine match without needing downloaded ONNX models in unit tests
    from app.vision.verifier_1to1 import Verification1To1Result

    def fake_verify_frames(self, frames_bgr, enrolled_embeddings, challenge_type="passive", mirrored=True, **kwargs):
        assert len(enrolled_embeddings) == 1
        assert np.allclose(enrolled_embeddings[0], enrolled_vec, atol=1e-4)
        return Verification1To1Result(
            decision="VERIFIED",
            verified=True,
            match_score=0.8123,
            max_template_score=0.8123,
            mean_template_score=0.8123,
            threshold_used=0.45,
            target_fpr=0.005,
            liveness_passed=True,
            liveness_score=0.86,
            liveness_details={"frame_count": len(frames_bgr)},
            face_quality_score=0.89,
            frames_analyzed=len(frames_bgr),
            valid_face_frames=len(frames_bgr),
            rejection_reason=None,
        )

    monkeypatch.setattr(Verifier1To1, "verify_frames", fake_verify_frames)

    # Create 4 minimal valid JPEG frame payloads
    _, buf = cv2.imencode(".jpg", np.full((120, 120, 3), 180, dtype=np.uint8))
    jpg_bytes = buf.tobytes()
    files = [("frames", (f"f{i}.jpg", jpg_bytes, "image/jpeg")) for i in range(4)]

    verify_res = client.post(
        "/api/v1/verify/1to1",
        headers=headers,
        data={
            "class_id": class_id,
            "roll_number": "24CS101",
            "challenge_id": challenge_id,
        },
        files=files,
    )
    assert verify_res.status_code == 200
    body = verify_res.json()
    assert body["verified"] is True
    assert body["decision"] == "VERIFIED"
    assert body["attendance_marked"] is True
    assert body["challenge_type"] == challenge_type
    assert body["target_fpr"] == 0.005

    # Verify attendance record was marked PRESENT with 1:1 liveness metadata
    db = SessionLocal()
    try:
        sess = db.get(AttendanceSession, body["session_id"])
        assert sess is not None
        rec = (
            db.query(AttendanceRecord)
            .filter(
                AttendanceRecord.session_id == sess.id,
                AttendanceRecord.student_id == student_id,
            )
            .first()
        )
        assert rec is not None
        assert rec.status == "PRESENT"
        assert rec.verification_method == "1to1_biometric_liveness"
        assert rec.liveness_passed is True
    finally:
        db.close()

    # 3. Replay of the same challenge_id must be blocked
    replay_res = client.post(
        "/api/v1/verify/1to1",
        headers=headers,
        data={
            "class_id": class_id,
            "student_id": student_id,
            "challenge_id": challenge_id,
        },
        files=files,
    )
    assert replay_res.status_code == 400
    assert "replay" in replay_res.json()["detail"].lower()

    # 4. Check metrics & logs endpoints
    metrics_res = client.get("/api/v1/verify/metrics", headers=headers)
    assert metrics_res.status_code == 200
    m = metrics_res.json()
    assert m["total_attempts"] >= 1
    assert m["verified_count"] >= 1
    assert m["target_fpr"] == 0.005

    logs_res = client.get("/api/v1/verify/logs", headers=headers)
    assert logs_res.status_code == 200
    assert len(logs_res.json()) >= 1


def test_verifier_1to1_rejects_any_multi_face_frame():
    enrolled = [_unit_vec(21)]
    seq = _make_live_face_sequence(n_frames=5, challenge="turn_right")

    class FakeDetector:
        def __init__(self) -> None:
            self.call_idx = 0

        def detect_faces(self, frame, **kwargs):
            s = seq[self.call_idx]
            self.call_idx += 1
            face1 = DetectedFace(
                bbox=s.bbox,
                bbox_norm=(0.3, 0.25, 0.7, 0.8),
                landmarks=s.landmarks,
                det_score=0.95,
                quality_score=0.88,
                embedding=enrolled[0],
                crop_bgr=s.face_crop_bgr,
            )
            # Inject a second significant face in 1 frame even though 4 single-face frames remain
            if self.call_idx == 2:
                face2 = DetectedFace(
                    bbox=(10.0, 10.0, 80.0, 80.0),
                    bbox_norm=(0.03, 0.03, 0.25, 0.25),
                    landmarks=s.landmarks,
                    det_score=0.90,
                    quality_score=0.85,
                    embedding=_unit_vec(99),
                    crop_bgr=s.face_crop_bgr,
                )
                return [face1, face2]
            return [face1]

    class FakeRecognizer:
        def extract_embedding(self, frame, face):
            return face.embedding

    verifier = Verifier1To1(threshold=0.45, liveness_min_score=0.50, min_frames=3)
    res = verifier.verify_frames(
        frames_bgr=[s.frame_bgr for s in seq],
        enrolled_embeddings=enrolled,
        challenge_type="turn_right",
        detector=FakeDetector(),
        recognizer=FakeRecognizer(),
    )
    assert res.verified is False
    assert res.decision == "REJECTED_QUALITY"
    assert "multiple faces" in (res.rejection_reason or "").lower()


def test_verify_1to1_requires_active_challenge_token(
    client: TestClient, teacher_token: str
):
    headers = {"Authorization": f"Bearer {teacher_token}"}
    db = SessionLocal()
    try:
        cls = Classroom(name="CS-402 Security", academic_year="2026-27", rows=4, columns=4)
        db.add(cls)
        db.flush()
        st = Student(
            roll_number="24CS102",
            full_name="Ananya Sharma",
            class_id=cls.id,
            consent_obtained=True,
            reference_image_count=1,
        )
        db.add(st)
        db.commit()
        class_id = cls.id
        student_id = st.id
    finally:
        db.close()

    # Passive challenge issuance must be blocked when REQUIRE_ACTIVE_LIVENESS=True
    passive_chal = client.post(
        "/api/v1/verify/challenge",
        headers=headers,
        json={"student_id": student_id, "class_id": class_id, "mode": "passive"},
    )
    assert passive_chal.status_code == 400
    assert "active liveness" in passive_chal.json()["detail"].lower()

    # Direct /verify/1to1 call without challenge_id must be blocked
    _, buf = cv2.imencode(".jpg", np.full((120, 120, 3), 180, dtype=np.uint8))
    files = [("frames", (f"f{i}.jpg", buf.tobytes(), "image/jpeg")) for i in range(3)]
    missing_token_res = client.post(
        "/api/v1/verify/1to1",
        headers=headers,
        data={"class_id": class_id, "student_id": student_id},
        files=files,
    )
    assert missing_token_res.status_code == 400
    assert "challenge_id" in missing_token_res.json()["detail"].lower()
