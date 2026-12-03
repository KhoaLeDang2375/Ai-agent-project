from typing import List, Dict
from app.embeddings import get_embeddings
from app.vectorstore import query_vector, get_collection_count
from app.reranker import rerank_candidates
from app.config import (
    TOP_K_CANDIDATES,
    TOP_K_PARENTS,
    DISTANCE_THRESHOLD,
    RERANK_SCORE_THRESHOLD,
)


def retrieve(
    question: str,
    top_candidates: int = TOP_K_CANDIDATES,
    top_parents: int = TOP_K_PARENTS,
    distance_threshold: float = DISTANCE_THRESHOLD,
) -> List[Dict]:
    """
    Hierarchical retrieval pipeline:
    1. Vector search Top-K Child chunks.
    2. Distance Thresholding: Filter out irrelevant chunks (distance > distance_threshold).
    3. Cross-Encoder Reranking: Rescore remaining candidates with high precision.
    4. Parent Expansion: Map top child chunks back to their full Parent Context.
    """
    if not question or not question.strip():
        return []

    if get_collection_count() == 0:
        return []

    # 1. Vector Search
    embeddings = get_embeddings([question])
    if not embeddings:
        return []

    q_embed = embeddings[0]
    raw = query_vector(q_embed, top_k=top_candidates)

    docs = raw.get("documents", [[]])[0] if raw.get("documents") else []
    distances = raw.get("distances", [[]])[0] if raw.get("distances") else []
    metadatas = raw.get("metadatas", [[]])[0] if raw.get("metadatas") else []

    # 2. Distance Thresholding
    valid_candidates = []
    for i in range(len(docs)):
        dist = distances[i] if i < len(distances) else None
        
        # Bỏ qua nếu khoảng cách vector vượt quá ngưỡng (quá xa / không liên quan)
        if dist is not None and dist > distance_threshold:
            continue

        meta = metadatas[i] if i < len(metadatas) else {}
        valid_candidates.append({
            "text": docs[i] if i < len(docs) else "",
            "distance": dist,
            "metadata": meta,
        })

    # Nếu không có đoạn nào vượt qua ngưỡng khoảng cách, xem như Context rỗng
    if not valid_candidates:
        return []

    # 3. Cross-Encoder Reranking
    reranked = rerank_candidates(
        query=question,
        candidates=valid_candidates,
        top_k=len(valid_candidates),
        min_score=RERANK_SCORE_THRESHOLD,
    )

    if not reranked:
        return []

    # 4. Parent Chunk Expansion & Deduplication
    parent_results = []
    seen_parents = set()

    for item in reranked:
        meta = item.get("metadata", {})
        parent_id = meta.get("parent_id")
        parent_text = meta.get("parent_text", "")
        child_text = item.get("text", "")

        # Fallback to child text if parent_text not stored
        final_text = parent_text if parent_text and parent_text.strip() else child_text
        dedup_key = parent_id if parent_id else final_text.strip()

        if dedup_key in seen_parents:
            continue
        seen_parents.add(dedup_key)

        parent_results.append({
            "text": final_text,                     # Ngữ cảnh Parent nạp cho LLM
            "child_snippet": child_text,           # Đoạn Child khớp từ khóa
            "score": item.get("distance"),          # Khoảng cách vector
            "rerank_score": item.get("rerank_score"),# Điểm Cross-Encoder
            "metadata": meta,
        })

        if len(parent_results) >= top_parents:
            break

    return parent_results


