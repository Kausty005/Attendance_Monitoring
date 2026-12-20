import time
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

from app.core.config import get_settings
from app.core.logging import get_logger
from app.database.session import SessionLocal
from app.models import (
    AttendanceRecord,
    AttendanceSession,
    Classroom,
    FaceEmbedding,
    Seating,
    Student,
)
from app.storage.embedding_storage import decrypt_embedding
from app.storage.image_storage import ImageStorage
from app.storage.video_storage import VideoStorage
from app.vision.attendance_engine import AttendanceDecisionEngine, infer_seat_from_bbox
from app.vision.embedding_matcher import EmbeddingMatcher
from app.vision.face_detector import FaceDetector
from app.vision.face_recognizer import FaceRecognizer
from app.vision.face_tracker import ByteFaceTracker
from app.vision.frame_selector import FrameSelector, ScoredFrame
from app.vision.identity_fusion import IdentityFusionEngine
from app.vision.image_enhancer import ImageEnhancer
from app.vision.video_processor import ExtractedFrame, VideoProcessor
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


def _update_session_progress(
    session_id: str,
    progress: int,
    stage: str,
    status: str = "processing",
) -> None:
    db = SessionLocal()
    try:
        sess = db.get(AttendanceSession, session_id)
        if sess:
            sess.processing_status = status
            sess.processing_progress = progress
            sess.processing_stage = stage
            db.commit()
    finally:
        db.close()


def _load_session_context(session_id: str, require_video: bool = True):
    db = SessionLocal()
    try:
        sess = db.get(AttendanceSession, session_id)
        if not sess:
            logger.error("AttendanceSession %s not found.", session_id)
            return None
        if require_video and not sess.video_path:
            raise ValueError("No video path recorded on session.")

        classroom = db.get(Classroom, sess.class_id)
        if not classroom:
            raise ValueError("Classroom not found for session.")

        students = (
            db.query(Student)
            .filter(Student.class_id == classroom.id, Student.status == "active")
            .all()
        )
        student_map: Dict[str, Student] = {s.id: s for s in students}
        enrolled_ids = [s.id for s in students]

        seating_rows = (
            db.query(Seating).filter(Seating.class_id == classroom.id).all()
        )
        expected_seats: Dict[str, str] = {
            sr.student_id: f"R{sr.row_number}-C{sr.seat_number}"
            for sr in seating_rows
        }

        emb_rows = (
            db.query(FaceEmbedding)
            .join(Student, FaceEmbedding.student_id == Student.id)
            .filter(Student.class_id == classroom.id, Student.status == "active")
            .all()
        )
        student_embeddings: Dict[str, List[np.ndarray]] = {}
        for er in emb_rows:
            vec = decrypt_embedding(er.encrypted_embedding)
            student_embeddings.setdefault(er.student_id, []).append(vec)

        return {
            "student_map": student_map,
            "enrolled_ids": enrolled_ids,
            "expected_seats": expected_seats,
            "student_embeddings": student_embeddings,
            "video_path": Path(sess.video_path) if sess.video_path else None,
            "rows": classroom.rows,
            "columns": classroom.columns,
            "calibration": classroom.camera_calibration,
        }
    finally:
        db.close()


def _execute_recognition_and_persist(
    session_id: str,
    selected: List[ScoredFrame],
    ctx: Dict,
    start_time: float,
    force_tiling: bool = False,
) -> None:
    image_storage = ImageStorage()
    student_map: Dict[str, Student] = ctx["student_map"]
    enrolled_ids: List[str] = ctx["enrolled_ids"]
    expected_seats: Dict[str, str] = ctx["expected_seats"]
    student_embeddings: Dict[str, List[np.ndarray]] = ctx["student_embeddings"]
    rows: int = ctx["rows"]
    columns: int = ctx["columns"]
    calibration = ctx["calibration"]

    # Stage 3–6: Enhancement, SCRFD Detection, ArcFace Extraction, ByteTrack
    _update_session_progress(session_id, 50, "Detecting faces & extracting embeddings...")
    enhancer = ImageEnhancer()
    detector = FaceDetector()
    recognizer = FaceRecognizer()
    tracker = ByteFaceTracker()

    frame_detection_counts: Dict[int, int] = {}
    for idx_sf, sf in enumerate(selected):
        enhanced_frame = enhancer.enhance_frame_for_detection(sf.frame.image_bgr)
        use_tiling = force_tiling or idx_sf in (0, len(selected) // 2)
        detections = detector.detect_faces(enhanced_frame, enable_tiling=use_tiling)
        frame_detection_counts[sf.frame.frame_index] = len(detections)
        for det in detections:
            if det.embedding is None:
                det.embedding = recognizer.extract_embedding(enhanced_frame, det)

        tracker.update(
            frame_index=sf.frame.frame_index,
            timestamp_sec=sf.frame.timestamp_sec,
            detections=detections,
        )

    best_frame = max(
        selected,
        key=lambda s: (
            frame_detection_counts.get(s.frame.frame_index, 0) * 2.0
            + s.metrics.composite_score
        ),
    )
    tracks = tracker.get_tracks(merge_fragmented=True)

    # Stage 7: FAISS Similarity Search & Multi-frame Quality-Weighted Fusion
    _update_session_progress(session_id, 75, "Matching ArcFace embeddings via FAISS...")
    matcher = EmbeddingMatcher(student_embeddings=student_embeddings)
    fusion = IdentityFusionEngine()
    fused_tracks = fusion.fuse_tracks(tracks, matcher)

    # Stage 8: Seating-Aware Verification & Attendance Decision
    _update_session_progress(session_id, 90, "Running seating-aware verification...")
    engine = AttendanceDecisionEngine()
    decisions = engine.evaluate(
        enrolled_student_ids=enrolled_ids,
        expected_seats=expected_seats,
        fused_tracks=fused_tracks,
        rows=rows,
        columns=columns,
        camera_calibration=calibration,
    )

    preview_rel = image_storage.save_session_frame(
        session_id, best_frame.frame.image_bgr, "preview.jpg"
    )

    detections_overlay = []
    unknown_faces = []
    duplicate_warnings_count = 0

    for ft in fused_tracks:
        best_obs = ft.track.best_observation
        preview_bbox = ft.track.bbox_for_frame(best_frame.frame.frame_index)
        st = student_map.get(ft.student_id) if ft.student_id else None
        seat_obs = infer_seat_from_bbox(
            preview_bbox or best_obs.bbox_norm, rows, columns, calibration
        )
        seat_exp = expected_seats.get(ft.student_id) if ft.student_id else None
        seat_match = (seat_exp == seat_obs) if seat_exp else None
        if ft.duplicate_warning:
            duplicate_warnings_count += 1

        if preview_bbox is not None:
            detections_overlay.append(
                {
                    "track_id": ft.track.track_id,
                    "bbox": list(preview_bbox),
                    "student_id": ft.student_id,
                    "student_name": st.full_name if st else None,
                    "roll_number": st.roll_number if st else None,
                    "detection_confidence": ft.detection_confidence,
                    "similarity_score": ft.similarity_score,
                    "face_quality_score": ft.face_quality_score,
                    "status": ft.status,
                    "seat_label": seat_obs,
                    "seat_match": seat_match,
                }
            )

        if ft.status == "unknown":
            crop_rel = image_storage.save_face_crop(
                session_id, best_obs.crop_bgr, ft.track.track_id
            )
            cand_st = (
                student_map.get(ft.best_candidate_id)
                if ft.best_candidate_id
                else None
            )
            unknown_faces.append(
                {
                    "track_id": ft.track.track_id,
                    "detection_confidence": ft.detection_confidence,
                    "face_quality_score": ft.face_quality_score,
                    "best_candidate_name": cand_st.full_name if cand_st else None,
                    "best_candidate_similarity": ft.best_candidate_similarity,
                    "bbox": list(best_obs.bbox_norm),
                    "crop_url": f"/api/v1/attendance/media/{crop_rel}",
                    "seat_observed": seat_obs,
                }
            )

    duration_sec = round(time.perf_counter() - start_time, 2)

    db = SessionLocal()
    try:
        sess = db.get(AttendanceSession, session_id)
        if not sess:
            return

        db.query(AttendanceRecord).filter(
            AttendanceRecord.session_id == session_id
        ).delete()

        for dec in decisions:
            db.add(
                AttendanceRecord(
                    session_id=session_id,
                    student_id=dec.student_id,
                    status=dec.status,
                    match_score=dec.match_score,
                    detection_confidence=dec.detection_confidence,
                    face_quality_score=dec.face_quality_score,
                    frame_observations=dec.frame_observations,
                    verification_method=dec.verification_method,
                    seat_expected=dec.seat_expected,
                    seat_observed=dec.seat_observed,
                    seat_consistent=dec.seat_consistent,
                    duplicate_warning=dec.duplicate_warning,
                    evidence_summary=dec.evidence_summary,
                )
            )

        sess.processing_status = "completed"
        sess.processing_progress = 100
        sess.processing_stage = "Recognition complete; remaining students can verify individually."
        sess.preview_frame_path = preview_rel
        sess.detections_json = detections_overlay
        sess.unknown_faces_json = unknown_faces
        sess.unknown_faces_count = len(unknown_faces)
        sess.duplicate_warnings_count = duplicate_warnings_count
        sess.processing_duration_sec = duration_sec
        db.commit()
    finally:
        db.close()

    logger.info(
        "Session %s processed in %.2fs (%d tracks, %d unknown).",
        session_id,
        duration_sec,
        len(fused_tracks),
        len(unknown_faces),
    )


def run_classroom_photo_pipeline(
    session_id: str, images_bgr: List[np.ndarray]
) -> None:
    """Execute classroom face recognition synchronously on teacher-captured photo(s)."""
    start_time = time.perf_counter()
    ctx = _load_session_context(session_id, require_video=False)
    if ctx is None:
        return

    try:
        selector = FrameSelector()
        candidates = [
            ExtractedFrame(frame_index=idx, timestamp_sec=float(idx), image_bgr=img)
            for idx, img in enumerate(images_bgr)
        ]
        selected = selector.select_top_frames(candidates, max_selected=len(candidates))
        _execute_recognition_and_persist(
            session_id=session_id,
            selected=selected,
            ctx=ctx,
            start_time=start_time,
            force_tiling=True,
        )
    except Exception as exc:
        logger.exception("Classroom photo pipeline failed for session %s: %s", session_id, exc)
        db = SessionLocal()
        try:
            sess = db.get(AttendanceSession, session_id)
            if sess:
                sess.processing_status = "failed"
                sess.processing_stage = "Processing failed"
                sess.error_message = str(exc)
                db.commit()
        finally:
            db.close()
        raise


def run_capture_pipeline(session_id: str) -> None:
    """Execute the complete 8-stage computer vision pipeline for a capture session."""
    start_time = time.perf_counter()
    settings = get_settings()
    video_storage = VideoStorage()

    ctx = _load_session_context(session_id, require_video=True)
    if ctx is None:
        return
    video_path: Optional[Path] = ctx["video_path"]

    try:
        # Stage 1: Video Ingestion
        _update_session_progress(session_id, 15, "Extracting candidate video frames...")
        video_proc = VideoProcessor(max_candidate_frames=settings.MAX_CANDIDATE_FRAMES)
        _, candidates = video_proc.extract_candidate_frames(video_path)

        # Stage 2: Frame Quality Selection
        _update_session_progress(session_id, 30, "Scoring frame sharpness & exposure...")
        selector = FrameSelector()
        selected = selector.select_top_frames(candidates, max_selected=6)

        _execute_recognition_and_persist(
            session_id=session_id,
            selected=selected,
            ctx=ctx,
            start_time=start_time,
            force_tiling=False,
        )

        if video_path and settings.DELETE_VIDEO_AFTER_PROCESSING:
            video_storage.delete_video(video_path)

    except Exception as exc:
        logger.exception("Pipeline failed for session %s: %s", session_id, exc)
        db = SessionLocal()
        try:
            sess = db.get(AttendanceSession, session_id)
            if sess:
                sess.processing_status = "failed"
                sess.processing_stage = "Processing failed"
                sess.error_message = str(exc)
                db.commit()
        finally:
            db.close()


@celery_app.task(name="attendai.process_capture_session")
def process_capture_session_task(session_id: str) -> None:
    run_capture_pipeline(session_id)
