from dataclasses import dataclass
from typing import Dict, List, Optional

import faiss
import numpy as np

from app.core.config import get_settings


@dataclass
class MatchCandidate:
    student_id: str
    similarity: float
    second_best_student_id: Optional[str]
    second_best_similarity: float
    is_confident: bool
    is_ambiguous: bool


class EmbeddingMatcher:
    """FAISS-backed cosine similarity matcher with ambiguity rejection."""

    def __init__(
        self,
        student_embeddings: Dict[str, List[np.ndarray]],
        similarity_threshold: Optional[float] = None,
        ambiguity_margin: Optional[float] = None,
    ) -> None:
        settings = get_settings()
        self.similarity_threshold = (
            similarity_threshold
            if similarity_threshold is not None
            else settings.RECOGNITION_SIMILARITY_THRESHOLD
        )
        self.ambiguity_margin = (
            ambiguity_margin
            if ambiguity_margin is not None
            else settings.AMBIGUITY_MARGIN_THRESHOLD
        )

        self._student_ids: List[str] = []
        vectors: List[np.ndarray] = []

        for student_id, emb_list in student_embeddings.items():
            for emb in emb_list:
                vec = np.asarray(emb, dtype=np.float32).reshape(-1)
                norm = float(np.linalg.norm(vec))
                if norm > 0:
                    vec = vec / norm
                vectors.append(vec)
                self._student_ids.append(student_id)

        self._index: Optional[faiss.IndexFlatIP] = None
        if vectors:
            mat = np.vstack(vectors).astype(np.float32)
            self._index = faiss.IndexFlatIP(mat.shape[1])
            self._index.add(mat)

    def match(self, query_embedding: Optional[np.ndarray]) -> Optional[MatchCandidate]:
        if self._index is None or query_embedding is None:
            return None

        q = np.asarray(query_embedding, dtype=np.float32).reshape(1, -1)
        norm = float(np.linalg.norm(q))
        if norm > 0:
            q = q / norm

        k = min(len(self._student_ids), 10)
        scores, indices = self._index.search(q, k)

        # Aggregate max similarity per distinct student_id
        best_per_student: Dict[str, float] = {}
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            sid = self._student_ids[int(idx)]
            val = float(score)
            if sid not in best_per_student or val > best_per_student[sid]:
                best_per_student[sid] = val

        if not best_per_student:
            return None

        ranked = sorted(best_per_student.items(), key=lambda x: x[1], reverse=True)
        top_sid, top_sim = ranked[0]
        second_sid, second_sim = ranked[1] if len(ranked) > 1 else (None, 0.0)

        above_thresh = top_sim >= self.similarity_threshold
        margin_ok = (len(ranked) == 1) or ((top_sim - second_sim) >= self.ambiguity_margin)
        is_ambiguous = above_thresh and not margin_ok
        is_confident = above_thresh and margin_ok

        return MatchCandidate(
            student_id=top_sid,
            similarity=round(top_sim, 4),
            second_best_student_id=second_sid,
            second_best_similarity=round(second_sim, 4),
            is_confident=is_confident,
            is_ambiguous=is_ambiguous,
        )
