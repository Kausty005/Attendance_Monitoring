import uuid
from pathlib import Path
import cv2
import numpy as np

from app.core.config import get_settings


class ImageStorage:
    def __init__(self) -> None:
        settings = get_settings()
        self.root = settings.STORAGE_ROOT / "images"
        self.ref_dir = self.root / "references"
        self.session_dir = self.root / "sessions"
        self.ref_dir.mkdir(parents=True, exist_ok=True)
        self.session_dir.mkdir(parents=True, exist_ok=True)

    def save_reference_image(self, student_id: str, data: bytes, ext: str = ".jpg") -> Path:
        student_dir = self.ref_dir / student_id
        student_dir.mkdir(parents=True, exist_ok=True)
        path = student_dir / f"{uuid.uuid4()}{ext}"
        path.write_bytes(data)
        return path

    def save_session_frame(self, session_id: str, image_bgr: np.ndarray, name: str = "preview.jpg") -> str:
        s_dir = self.session_dir / session_id
        s_dir.mkdir(parents=True, exist_ok=True)
        out_path = s_dir / name
        cv2.imwrite(str(out_path), image_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
        return str(out_path.relative_to(self.root)).replace("\\", "/")

    def save_face_crop(self, session_id: str, image_bgr: np.ndarray, track_id: int) -> str:
        s_dir = self.session_dir / session_id / "crops"
        s_dir.mkdir(parents=True, exist_ok=True)
        out_path = s_dir / f"track_{track_id}.jpg"
        cv2.imwrite(str(out_path), image_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        return str(out_path.relative_to(self.root)).replace("\\", "/")

    def resolve_safe_path(self, relative_path: str) -> Path:
        candidate = (self.root / relative_path).resolve()
        if not str(candidate).startswith(str(self.root.resolve())):
            raise ValueError("Invalid image path")
        return candidate
