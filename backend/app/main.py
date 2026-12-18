from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import (
    attendance,
    auth,
    capture,
    classes,
    reports,
    seating,
    students,
    verify,
)
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.core.security import hash_password
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.models import User
from app.storage.video_storage import VideoStorage

settings = get_settings()
configure_logging(settings.DEBUG)
logger = get_logger(__name__)


def _seed_initial_users() -> None:
    db = SessionLocal()
    try:
        if db.query(User).count() > 0:
            return
        admin = User(
            name="System Administrator",
            email=settings.SEED_ADMIN_EMAIL.lower(),
            password_hash=hash_password(settings.SEED_ADMIN_PASSWORD),
            role="admin",
        )
        teacher = User(
            name="Faculty Instructor",
            email=settings.SEED_TEACHER_EMAIL.lower(),
            password_hash=hash_password(settings.SEED_TEACHER_PASSWORD),
            role="teacher",
        )
        db.add_all([admin, teacher])
        db.commit()
        logger.info("Seeded initial admin & teacher accounts.")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    _seed_initial_users()
    removed = VideoStorage().purge_expired_videos()
    if removed:
        logger.info("Purged %d expired classroom video(s) per retention policy.", removed)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(classes.router, prefix="/api/v1")
app.include_router(students.router, prefix="/api/v1")
app.include_router(seating.router, prefix="/api/v1")
app.include_router(capture.router, prefix="/api/v1")
app.include_router(attendance.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")
app.include_router(verify.router, prefix="/api/v1")


@app.get("/health")
def health_check():
    return {"status": "ok", "service": settings.APP_NAME}
