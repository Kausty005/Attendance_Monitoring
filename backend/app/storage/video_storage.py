import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.core.config import get_settings
from app.core.exceptions import BadRequestError
from app.core.logging import get_logger

logger = get_logger(__name__)

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov", ".mkv", ".avi"}
MAX_VIDEO_SIZE_BYTES = 250 * 1024 * 1024  # 250 MB


class VideoStorage:
    def __init__(self) -> None:
        settings = get_settings()
        self.root = settings.STORAGE_ROOT / "videos"
        self.root.mkdir(parents=True, exist_ok=True)

    def save_upload(self, filename: str, content: bytes) -> Path:
        ext = Path(filename).suffix.lower() or ".webm"
        if ext not in ALLOWED_VIDEO_EXTENSIONS:
            raise BadRequestError(
                f"Unsupported video format '{ext}'. Allowed: {sorted(ALLOWED_VIDEO_EXTENSIONS)}"
            )
        if len(content) == 0:
            raise BadRequestError("Uploaded video file is empty.")
        if len(content) > MAX_VIDEO_SIZE_BYTES:
            raise BadRequestError("Uploaded video exceeds 250 MB limit.")

        target = self.root / f"{uuid.uuid4()}{ext}"
        target.write_bytes(content)
        return target

    def delete_video(self, path: str | Path | None) -> None:
        if not path:
            return
        p = Path(path)
        if p.exists() and p.is_file():
            try:
                p.unlink()
            except OSError as exc:
                logger.warning("Failed to delete video %s: %s", p, exc)

    def purge_expired_videos(self) -> int:
        settings = get_settings()
        cutoff = datetime.now(timezone.utc) - timedelta(
            hours=settings.VIDEO_RETENTION_HOURS
        )
        removed = 0
        for item in self.root.iterdir():
            if not item.is_file():
                continue
            mtime = datetime.fromtimestamp(item.stat().st_mtime, tz=timezone.utc)
            if mtime < cutoff:
                self.delete_video(item)
                removed += 1
        return removed
