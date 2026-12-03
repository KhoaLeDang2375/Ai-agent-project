import logging
from typing import List, Dict, Optional
from app.config import RERANKER_MODEL, RERANK_SCORE_THRESHOLD

logger = logging.getLogger(__name__)

_RERANKER_INSTANCE = None


def get_reranker():
    """Lazy load CrossEncoder model instance."""
    global _RERANKER_INSTANCE
    if _RERANKER_INSTANCE is None:
        try:
            from sentence_transformers import CrossEncoder
            logger.info(f"Loading CrossEncoder model: {RERANKER_MODEL}")
            _RERANKER_INSTANCE = CrossEncoder(RERANKER_MODEL)
        except Exception as e:
            logger.warning(f"Could not load CrossEncoder ({e}). Reranking will fallback to vector order.")
            _RERANKER_INSTANCE = False
    return _RERANKER_INSTANCE


def rerank_candidates(
    query: str,
    candidates: List[Dict],
    top_k: int = 5,
    min_score: Optional[float] = None,
) -> List[Dict]:
    """
    Rerank retrieved candidate chunks using Cross-Encoder.
    Candidates should have at least 'text' key.
    Returns list of candidates with added 'rerank_score' key, sorted descending by score.
    """
    if not candidates:
        return []

    model = get_reranker()
    if not model:
        # Fallback if sentence-transformers is not available
        return candidates[:top_k]

    # Prepare (query, doc_text) pairs
    pairs = [(query, c.get("text", "")) for c in candidates]
    try:
        scores = model.predict(pairs)
        
        # Attach score and sort
        scored_candidates = []
        for c, score in zip(candidates, scores):
            c_copy = dict(c)
            c_copy["rerank_score"] = float(score)
            
            # Apply minimum score filter if provided
            if min_score is not None and c_copy["rerank_score"] < min_score:
                continue
            scored_candidates.append(c_copy)

        scored_candidates.sort(key=lambda x: x["rerank_score"], reverse=True)
        return scored_candidates[:top_k]
    except Exception as e:
        logger.error(f"Error during reranking: {e}")
        return candidates[:top_k]
