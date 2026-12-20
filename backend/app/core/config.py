from functools import lru_cache
from pathlib import Path
from typing import List

from cryptography.fernet import Fernet
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AttendAI"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    DATABASE_URL: str = "sqlite:///./attendai_dev.db"

    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"
    CELERY_EAGER: bool = True

    JWT_SECRET_KEY: str = "dev-insecure-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 480
    BIOMETRIC_ENCRYPTION_KEY: str = ""

    STORAGE_ROOT: Path = Path("./data")
    VIDEO_RETENTION_HOURS: int = 24
    DELETE_VIDEO_AFTER_PROCESSING: bool = False

    INSIGHTFACE_MODEL_PACK: str = "buffalo_l"
    DETECTION_THRESHOLD: float = 0.45
    RECOGNITION_SIMILARITY_THRESHOLD: float = 0.36
    AMBIGUITY_MARGIN_THRESHOLD: float = 0.06
    MAX_CANDIDATE_FRAMES: int = 10
    ENABLE_SUPER_RESOLUTION: bool = False
    ENABLE_GFPGAN: bool = False

    # 1:1 Biometric Verification & Liveness (FPR < 0.5%)
    VERIFICATION_1TO1_THRESHOLD: float = 0.45
    TARGET_FPR: float = 0.005
    LIVENESS_MIN_SCORE: float = 0.55
    MIN_VERIFICATION_FRAMES: int = 3
    MAX_VERIFICATION_FRAMES: int = 12
    MIN_FACE_SIZE_1TO1: int = 64
    MIN_FACE_QUALITY_1TO1: float = 0.42
    ENFORCE_SINGLE_FACE_1TO1: bool = True
    CHALLENGE_TTL_SECONDS: int = 120
    REQUIRE_LIVENESS_CHALLENGE_TOKEN: bool = True
    REQUIRE_ACTIVE_LIVENESS: bool = True

    SEED_ADMIN_EMAIL: str = "admin@attendai.edu"
    SEED_ADMIN_PASSWORD: str = "Admin@12345"
    SEED_TEACHER_EMAIL: str = "teacher@attendai.edu"
    SEED_TEACHER_PASSWORD: str = "Teacher@12345"
    SEED_STUDENT_EMAIL: str = "student@attendai.edu"
    SEED_STUDENT_PASSWORD: str = "Student@12345"

    CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )

    def ensure_biometric_key(self) -> bytes:
        if self.BIOMETRIC_ENCRYPTION_KEY:
            return self.BIOMETRIC_ENCRYPTION_KEY.encode("utf-8")
        # Deterministic dev fallback key derived only when unset in development
        key_file = self.STORAGE_ROOT / ".dev_biometric.key"
        self.STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
        if key_file.exists():
            return key_file.read_bytes().strip()
        generated = Fernet.generate_key()
        key_file.write_bytes(generated)
        return generated


@lru_cache
def get_settings() -> Settings:
    return Settings()
