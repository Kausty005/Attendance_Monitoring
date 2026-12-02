import numpy as np

from app.storage.embedding_storage import decrypt_embedding, encrypt_embedding
from app.vision.attendance_engine import AttendanceDecisionEngine
from app.vision.embedding_matcher import EmbeddingMatcher
from app.vision.face_tracker import FaceTrack, TrackObservation
from app.vision.identity_fusion import IdentityFusionEngine


def _unit_vec(seed: int, dim: int = 512) -> np.ndarray:
    rng = np.random.default_rng(seed)
    v = rng.normal(size=dim).astype(np.float32)
    return v / np.linalg.norm(v)


def test_embedding_encryption_roundtrip():
    vec = _unit_vec(7)
    token = encrypt_embedding(vec)
    assert isinstance(token, bytes)
    restored = decrypt_embedding(token)
    assert np.allclose(vec, restored, atol=1e-5)


def test_faiss_matcher_and_duplicate_fusion_and_seating_engine():
    s1 = _unit_vec(101)
    s2 = _unit_vec(202)
    matcher = EmbeddingMatcher(
        student_embeddings={"stu-1": [s1], "stu-2": [s2]},
        similarity_threshold=0.45,
        ambiguity_margin=0.06,
    )

    # Track 1 clearly matches stu-1
    t1 = FaceTrack(track_id=1)
    t1.update(
        TrackObservation(
            frame_index=0,
            timestamp_sec=0.0,
            bbox_norm=(0.1, 0.1, 0.2, 0.2),
            det_score=0.92,
            quality_score=0.88,
            embedding=s1,
            crop_bgr=np.zeros((32, 32, 3), dtype=np.uint8),
        )
    )

    fusion = IdentityFusionEngine()
    fused = fusion.fuse_tracks([t1], matcher)
    assert len(fused) == 1
    assert fused[0].student_id == "stu-1"
    assert fused[0].status == "matched"

    # Evaluate attendance for stu-1 (observed) and stu-2 (not observed -> UNVERIFIED, never ABSENT)
    engine = AttendanceDecisionEngine()
    decisions = engine.evaluate(
        enrolled_student_ids=["stu-1", "stu-2"],
        expected_seats={"stu-1": "R1-C1", "stu-2": "R1-C2"},
        fused_tracks=fused,
        rows=5,
        columns=5,
        camera_calibration=None,
    )
    by_id = {d.student_id: d for d in decisions}
    assert by_id["stu-1"].status == "PRESENT"
    assert by_id["stu-2"].status == "UNVERIFIED"
