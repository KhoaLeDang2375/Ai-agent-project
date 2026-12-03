import logging
from typing import Any, Dict, List, Optional

from backend.core.config import resolve_device

logger = logging.getLogger(__name__)


class CrossEncoderRerankerProvider:
    """Lazy-loaded Cross-Encoder reranker with graceful fallback."""

    def __init__(
        self,
        model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
        device: str = "auto",
        enabled: bool = True,
    ) -> None:
        self.model_name = model_name
        self.device_pref = device
        self.enabled = enabled
        self._model = None
        self._load_failed = False

    def _get_model(self):
        if not self.enabled or self._load_failed:
            return None
        if self._model is None:
            try:
                from sentence_transformers import CrossEncoder

                resolved = resolve_device(self.device_pref)
                logger.info("Loading CrossEncoder '%s' on %s", self.model_name, resolved)
                self._model = CrossEncoder(self.model_name, device=resolved)
            except Exception as exc:
                logger.warning(
                    "Could not load CrossEncoder (%s); falling back to vector order.",
                    exc,
                )
                self._load_failed = True
                return None
        return self._model

    def rerank(
        self,
        query: str,
        candidates: List[Dict[str, Any]],
        top_k: int = 5,
        min_score: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """Score (query, candidate['text']) pairs, filter, and return top_k descending."""
        if not candidates:
            return []

        model = self._get_model()
        if model is None:
            return candidates[:top_k]

        pairs = [(query, str(c.get("text", ""))) for c in candidates]
        try:
            scores = model.predict(pairs)
            scored: List[Dict[str, Any]] = []
            for candidate, score in zip(candidates, scores):
                score_val = float(score)
                if min_score is not None and score_val < min_score:
                    continue
                item = dict(candidate)
                item["rerank_score"] = score_val
                scored.append(item)

            scored.sort(key=lambda x: x["rerank_score"], reverse=True)
            return scored[:top_k]
        except Exception as exc:
            logger.error("CrossEncoder rerank failed (%s); returning vector order.", exc)
            return candidates[:top_k]
