# AttendAI — Intelligent Classroom Attendance Platform

AttendAI is a production-style AI biometric attendance platform supporting **1:1 mobile camera biometric verification with liveness detection (FPR < 0.5%)** as well as multi-student classroom video attendance, combining SCRFD face detection, encrypted ArcFace embeddings, hybrid passive + active liveness detection, and audit logging.

---
## Architecture

- **Frontend (`frontend/`)**: React + TypeScript + Vite + Tailwind CSS + Framer Motion + Recharts + TanStack Query + React Router. Includes `/verify` for smartphone front-camera **1:1 Biometric Check-In** with real-time challenge-response liveness.
- **Backend (`backend/`)**: FastAPI + SQLAlchemy 2.0 + PostgreSQL/SQLite + Alembic + Redis + Celery.
- **Computer Vision & Biometric Pipeline (`backend/app/vision/`)**:
  1. `verifier_1to1.py` — **1:1 Identity Verification Engine**: single-face enforcement, quality/resolution gating, TTA-flipped ArcFace embedding fusion, and strict 1:1 comparison calibrated for `< 0.5%` False Positive Rate (`VERIFICATION_1TO1_THRESHOLD=0.45`).
  2. `liveness_detector.py` — **Hybrid Passive + Active Liveness & Anti-Spoofing**: temporal frame-diversity check, 2D FFT screen Moire detection, YCrCb/HSV skin chrominance & glare check, rectangular bezel border detection, and active challenge verification (`turn_left`, `turn_right`, `nod`, `blink`).
  3. `video_processor.py` — Video validation, timestamping, candidate frame extraction, corrupt frame rejection.
  2. `frame_selector.py` — OpenCV Laplacian sharpness, exposure/brightness, and contrast scoring.
  3. `image_enhancer.py` — CLAHE, denoising, gamma correction, mild sharpening, optional Real-ESRGAN / GFPGAN hooks (original and enhanced crops kept strictly separate; GFPGAN is visual-only).
  4. `face_detector.py` — Multi-scale SCRFD face detection + 5-point landmarks + tiled 4K pass for distant back-row faces.
  5. `face_quality.py` — Size, sharpness, pose symmetry, brightness, and detection confidence scoring.
  6. `face_aligner.py` — 5-point similarity transform alignment to 112x112 ArcFace template.
  7. `face_recognizer.py` — L2-normalized 512-d ArcFace embeddings.
  8. `face_tracker.py` — ByteTrack-inspired two-stage IoU tracker across frames.
  9. `embedding_matcher.py` — FAISS `IndexFlatIP` cosine similarity search with calibrated threshold and ambiguity margin rejection.
  10. `identity_fusion.py` — Quality-weighted multi-frame fusion and duplicate identity detection.
  11. `attendance_engine.py` — Seating-aware verification (secondary evidence only) and safe attendance states (`PRESENT`, `UNVERIFIED`, and teacher-confirmed `ABSENT`).

---

## Privacy, Security & Policy

- **Never Auto-Absent**: Unrecognized, occluded, or ambiguous students are marked `UNVERIFIED` until reviewed by the teacher.
- **Encrypted Biometrics**: Face embeddings are encrypted at rest with Fernet (`BIOMETRIC_ENCRYPTION_KEY`) and are never exposed via frontend APIs.
- **Consent & Audit Trail**: Student enrollment tracks consent status, and all biometric enrollments, attendance overrides, and session approvals are written to `audit_logs`.
- **Video Retention**: Raw classroom videos can be deleted immediately after processing (`DELETE_VIDEO_AFTER_PROCESSING=true`) or purged automatically after `VIDEO_RETENTION_HOURS`.

---

## Model Licensing & Deployment Permissions

- **InsightFace (`buffalo_l`: SCRFD-10GF + ArcFace ResNet50)**: Pretrained weights provided by InsightFace are licensed for **non-commercial research and academic evaluation** unless a separate commercial license is obtained. Set `INSIGHTFACE_MODEL_PACK` in `.env` to swap packs or custom-licensed ONNX weights.
- **Real-ESRGAN / GFPGAN**: Disabled by default (`ENABLE_SUPER_RESOLUTION=false`, `ENABLE_GFPGAN=false`). GFPGAN is strictly restricted to optional visual restoration and is never used as identity evidence.

---

## Quick Start (Docker Compose — Recommended)

```bash
docker compose up --build
```

Services started:
- **Frontend**: http://localhost:5173
- **Backend API**: http://localhost:8000 (Swagger docs at `/docs`)
- **PostgreSQL**: `localhost:5432`
- **Redis**: `localhost:6379`
- **Celery AI Worker**: background video processing

Default bootstrap accounts (created on first run if `users` table is empty):
- **Admin**: `admin@attendai.edu` / `Admin@12345`
- **Teacher**: `teacher@attendai.edu` / `Teacher@12345`

---

## Local Development Setup

### 1. Backend
```bash
cd backend
cp .env.example .env
# For local dev without Postgres/Redis, set DATABASE_URL=sqlite:///./attendai_dev.db and CELERY_EAGER=true
pip install -r requirements.txt
alembic upgrade head  # when using PostgreSQL
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```

### 3. Run Backend Tests & FPR (< 0.5%) Calibration
```bash
cd backend
pytest -v
python scripts/evaluate_fpr.py --dataset lfw --max-pairs 400
```

END
