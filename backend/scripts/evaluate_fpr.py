"""
FPR (< 0.5%) Calibration & Biometric Evaluation Script for 1:1 ArcFace Verification.

Usage:
    python scripts/evaluate_fpr.py --dataset lfw --max-pairs 600
    python scripts/evaluate_fpr.py --dataset dir --data-dir ./my_faces

Outputs a calibrated threshold achieving False Positive Rate (FPR) < 0.5%
and writes `app/vision/calibration_report.json`.
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import numpy as np

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.vision.face_detector import FaceDetector  # noqa: E402
from app.vision.face_recognizer import FaceRecognizer  # noqa: E402
from app.vision.verifier_1to1 import Verifier1To1  # noqa: E402


def _extract_embedding(
    img_bgr: np.ndarray,
    detector: FaceDetector,
    recognizer: FaceRecognizer,
) -> Optional[np.ndarray]:
    # Pad and upscale small benchmark images (e.g. LFW 94x125) so SCRFD has clear margin
    h, w = img_bgr.shape[:2]
    if min(h, w) < 160:
        scale = 240.0 / float(min(h, w))
        img_bgr = cv2.resize(
            img_bgr,
            (int(round(w * scale)), int(round(h * scale))),
            interpolation=cv2.INTER_CUBIC,
        )
    padded = cv2.copyMakeBorder(
        img_bgr, 64, 64, 64, 64, cv2.BORDER_CONSTANT, value=(128, 128, 128)
    )

    faces = detector.detect_faces(
        padded,
        enable_tiling=False,
        det_thresh_override=0.20,
        tta_flip=True,
    )
    if not faces:
        return None
    primary = max(
        faces,
        key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]) * f.det_score,
    )
    if primary.embedding is not None:
        return primary.embedding
    return recognizer.extract_embedding(padded, primary)


def _load_lfw_pairs(max_pairs: int) -> List[Tuple[np.ndarray, np.ndarray, int]]:
    from sklearn.datasets import fetch_lfw_pairs

    dataset = fetch_lfw_pairs(subset="test", color=True, resize=1.0)
    pairs = dataset.pairs
    targets = dataset.target  # 1 = same person, 0 = different people

    # Sample balanced genuine and impostor pairs up to max_pairs
    pos_idx = np.where(targets == 1)[0]
    neg_idx = np.where(targets == 0)[0]
    half = max_pairs // 2
    chosen = np.concatenate([pos_idx[:half], neg_idx[:half]])

    samples: List[Tuple[np.ndarray, np.ndarray, int]] = []
    for idx in chosen:
        img1_rgb = pairs[idx, 0]
        img2_rgb = pairs[idx, 1]
        if img1_rgb.dtype != np.uint8:
            scale1 = 255.0 if float(np.max(img1_rgb)) <= 1.5 else 1.0
            scale2 = 255.0 if float(np.max(img2_rgb)) <= 1.5 else 1.0
            img1_rgb = np.clip(img1_rgb * scale1, 0, 255).astype(np.uint8)
            img2_rgb = np.clip(img2_rgb * scale2, 0, 255).astype(np.uint8)
        samples.append(
            (
                cv2.cvtColor(img1_rgb, cv2.COLOR_RGB2BGR),
                cv2.cvtColor(img2_rgb, cv2.COLOR_RGB2BGR),
                int(targets[idx]),
            )
        )
    return samples


def _load_dir_pairs(
    data_dir: Path, max_pairs: int
) -> List[Tuple[np.ndarray, np.ndarray, int]]:
    identities: dict[str, List[Path]] = {}
    for person_dir in sorted(data_dir.iterdir()):
        if not person_dir.is_dir():
            continue
        imgs = [
            p
            for p in sorted(person_dir.iterdir())
            if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
        ]
        if imgs:
            identities[person_dir.name] = imgs

    names = list(identities.keys())
    if len(names) < 2:
        raise ValueError("Need at least 2 identity folders in --data-dir.")

    genuine: List[Tuple[np.ndarray, np.ndarray, int]] = []
    impostor: List[Tuple[np.ndarray, np.ndarray, int]] = []

    for name in names:
        files = identities[name]
        for i in range(len(files)):
            for j in range(i + 1, len(files)):
                im1 = cv2.imread(str(files[i]))
                im2 = cv2.imread(str(files[j]))
                if im1 is not None and im2 is not None:
                    genuine.append((im1, im2, 1))

    rng = np.random.default_rng(42)
    target_neg = min(max_pairs // 2, max(len(genuine), 100))
    while len(impostor) < target_neg:
        a, b = rng.choice(names, size=2, replace=False)
        fa = rng.choice(identities[a])
        fb = rng.choice(identities[b])
        im1 = cv2.imread(str(fa))
        im2 = cv2.imread(str(fb))
        if im1 is not None and im2 is not None:
            impostor.append((im1, im2, 0))

    return genuine[: max_pairs // 2] + impostor


def compute_metrics(
    scores: np.ndarray, labels: np.ndarray, target_fpr: float = 0.005
) -> dict:
    from sklearn.metrics import roc_auc_score, roc_curve

    fpr_arr, tpr_arr, thresh_arr = roc_curve(labels, scores)
    auc = float(roc_auc_score(labels, scores))

    # Equal Error Rate (FPR == FRR)
    fnr_arr = 1.0 - tpr_arr
    eer_idx = int(np.nanargmin(np.abs(fnr_arr - fpr_arr)))
    eer = float((fpr_arr[eer_idx] + fnr_arr[eer_idx]) / 2.0)

    # Sweep clean fixed thresholds for reporting & operating point selection
    sweep = []
    recommended_threshold = 0.45
    achieved_fpr = 0.0
    achieved_tpr = 0.0
    achieved_frr = 1.0
    found_operating_point = False

    for t in np.round(np.arange(0.20, 0.76, 0.02), 2):
        preds = scores >= t
        fp = int(np.sum(preds & (labels == 0)))
        tn = int(np.sum((~preds) & (labels == 0)))
        tp = int(np.sum(preds & (labels == 1)))
        fn = int(np.sum((~preds) & (labels == 1)))

        fpr = fp / max(fp + tn, 1)
        tpr = tp / max(tp + fn, 1)
        frr = 1.0 - tpr
        sweep.append(
            {
                "threshold": float(t),
                "fpr": round(fpr, 5),
                "tpr": round(tpr, 5),
                "frr": round(frr, 5),
            }
        )
        if not found_operating_point and fpr <= target_fpr:
            recommended_threshold = float(t)
            achieved_fpr = round(fpr, 5)
            achieved_tpr = round(tpr, 5)
            achieved_frr = round(frr, 5)
            found_operating_point = True

    settings = get_settings()
    cfg_t = settings.VERIFICATION_1TO1_THRESHOLD
    cfg_preds = scores >= cfg_t
    cfg_fp = int(np.sum(cfg_preds & (labels == 0)))
    cfg_tn = int(np.sum((~cfg_preds) & (labels == 0)))
    cfg_tp = int(np.sum(cfg_preds & (labels == 1)))
    cfg_fn = int(np.sum((~cfg_preds) & (labels == 1)))
    cfg_fpr = round(cfg_fp / max(cfg_fp + cfg_tn, 1), 5)
    cfg_tpr = round(cfg_tp / max(cfg_tp + cfg_fn, 1), 5)

    return {
        "roc_auc": round(auc, 5),
        "eer": round(eer, 5),
        "target_fpr": target_fpr,
        "recommended_threshold": recommended_threshold,
        "achieved_fpr_at_recommended": achieved_fpr,
        "achieved_tpr_at_recommended": achieved_tpr,
        "achieved_frr_at_recommended": achieved_frr,
        "configured_threshold": cfg_t,
        "configured_threshold_fpr": cfg_fpr,
        "configured_threshold_tpr": cfg_tpr,
        "passes_target_fpr": cfg_fpr <= target_fpr,
        "threshold_sweep": sweep,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Calibrate 1:1 ArcFace FPR < 0.5%")
    parser.add_argument("--dataset", choices=["lfw", "dir"], default="lfw")
    parser.add_argument("--data-dir", type=Path, default=None)
    parser.add_argument("--max-pairs", type=int, default=400)
    parser.add_argument("--target-fpr", type=float, default=0.005)
    args = parser.parse_args()

    if args.dataset == "lfw":
        pairs = _load_lfw_pairs(args.max_pairs)
    else:
        if args.data_dir is None:
            raise SystemExit("--data-dir is required when --dataset=dir")
        pairs = _load_dir_pairs(args.data_dir, args.max_pairs)

    detector = FaceDetector()
    recognizer = FaceRecognizer()

    scores: List[float] = []
    labels: List[int] = []
    failed_det = 0

    for img1, img2, label in pairs:
        e1 = _extract_embedding(img1, detector, recognizer)
        e2 = _extract_embedding(img2, detector, recognizer)
        if e1 is None or e2 is None:
            failed_det += 1
            continue
        scores.append(Verifier1To1.cosine_similarity(e1, e2))
        labels.append(label)

    if len(scores) < 10:
        raise SystemExit(f"Too few valid pairs evaluated ({len(scores)}).")

    scores_arr = np.asarray(scores, dtype=np.float32)
    labels_arr = np.asarray(labels, dtype=np.int32)
    metrics = compute_metrics(scores_arr, labels_arr, target_fpr=args.target_fpr)

    report = {
        "dataset": args.dataset,
        "pairs_requested": len(pairs),
        "pairs_evaluated": len(scores),
        "genuine_pairs": int(np.sum(labels_arr == 1)),
        "impostor_pairs": int(np.sum(labels_arr == 0)),
        "detection_rate": round(len(scores) / max(len(pairs), 1), 4),
        "model_pack": get_settings().INSIGHTFACE_MODEL_PACK,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        **metrics,
    }

    out_path = BACKEND_ROOT / "app" / "vision" / "calibration_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"\nSaved calibration report to {out_path}")


if __name__ == "__main__":
    main()
