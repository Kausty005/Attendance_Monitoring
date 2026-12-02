from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class EnhancedCropPair:
    """Keeps original and enhanced crops strictly separate."""
    original_bgr: np.ndarray
    enhanced_bgr: np.ndarray
    restored_visual_bgr: Optional[np.ndarray] = None
    applied_steps: tuple[str, ...] = ()


class ImageEnhancer:
    """Stage 3: Classical CV enhancement + optional super-resolution / visual restoration."""

    def __init__(self) -> None:
        settings = get_settings()
        self.enable_sr = settings.ENABLE_SUPER_RESOLUTION
        self.enable_gfpgan = settings.ENABLE_GFPGAN

    def enhance_frame_for_detection(self, image_bgr: np.ndarray) -> np.ndarray:
        """Apply gentle CLAHE + gamma adjustment when classroom lighting is dim."""
        gray_mean = float(np.mean(cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)))
        out = image_bgr.copy()

        if gray_mean < 95.0:
            gamma = 1.25
            inv_gamma = 1.0 / gamma
            table = np.array(
                [((i / 255.0) ** inv_gamma) * 255 for i in range(256)],
                dtype=np.uint8,
            )
            out = cv2.LUT(out, table)

        lab = cv2.cvtColor(out, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
        l_clahe = clahe.apply(l_ch)
        merged = cv2.merge((l_clahe, a_ch, b_ch))
        return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)

    def enhance_face_crop(self, crop_bgr: np.ndarray) -> EnhancedCropPair:
        """Enhance small/low-contrast face crops while preserving the original crop."""
        steps: list[str] = []
        enhanced = crop_bgr.copy()

        # Mild denoising for distant noisy crops
        if min(enhanced.shape[:2]) < 96:
            enhanced = cv2.fastNlMeansDenoisingColored(enhanced, None, 4, 4, 7, 15)
            steps.append("denoise")

        # CLAHE on luminance
        lab = cv2.cvtColor(enhanced, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(4, 4))
        enhanced = cv2.cvtColor(
            cv2.merge((clahe.apply(l_ch), a_ch, b_ch)), cv2.COLOR_LAB2BGR
        )
        steps.append("clahe")

        # Mild unsharp mask
        gaussian = cv2.GaussianBlur(enhanced, (0, 0), 1.0)
        enhanced = cv2.addWeighted(enhanced, 1.2, gaussian, -0.2, 0)
        steps.append("mild_sharpen")

        # Optional Real-ESRGAN (only if enabled & installed)
        if self.enable_sr and min(crop_bgr.shape[:2]) < 64:
            sr = self._try_realesrgan(enhanced)
            if sr is not None:
                enhanced = sr
                steps.append("realesrgan")

        # Optional GFPGAN (strictly visual restoration, NEVER authoritative identity evidence)
        restored_visual = None
        if self.enable_gfpgan:
            restored_visual = self._try_gfpgan(crop_bgr)

        return EnhancedCropPair(
            original_bgr=crop_bgr,
            enhanced_bgr=enhanced,
            restored_visual_bgr=restored_visual,
            applied_steps=tuple(steps),
        )

    @staticmethod
    def _try_realesrgan(image_bgr: np.ndarray) -> Optional[np.ndarray]:
        try:
            from realesrgan import RealESRGANer  # type: ignore  # noqa: F401
            logger.debug("Real-ESRGAN hook available; skipping without weights path.")
            return None
        except ImportError:
            return None

    @staticmethod
    def _try_gfpgan(image_bgr: np.ndarray) -> Optional[np.ndarray]:
        try:
            from gfpgan import GFPGANer  # type: ignore  # noqa: F401
            logger.debug("GFPGAN hook available; visual-only restoration disabled without weights.")
            return None
        except ImportError:
            return None
