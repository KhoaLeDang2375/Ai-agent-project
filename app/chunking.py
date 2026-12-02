import uuid
from typing import List, Dict, Tuple
from app.config import (
    PARENT_CHUNK_SIZE,
    PARENT_CHUNK_OVERLAP,
    CHILD_CHUNK_SIZE,
    CHILD_CHUNK_OVERLAP,
)


def split_text_into_spans(text: str, chunk_size: int, overlap: int) -> List[Tuple[int, int, str]]:
    """Split text into overlapping character spans."""
    spans = []
    start = 0
    text_len = len(text)
    if text_len == 0:
        return spans

    while start < text_len:
        end = min(start + chunk_size, text_len)
        span_text = text[start:end]
        spans.append((start, end, span_text))
        if end == text_len:
            break
        start = end - overlap
        if start < 0:
            start = 0
    return spans


def document_to_chunks(document: Dict) -> List[Dict]:
    """
    Convert Document (with pages) into hierarchical Parent-Child chunks.
    Returns a list of Child chunk dictionaries, each linked to its Parent chunk text & ID.
    """
    child_chunks = []
    doc_id = document.get("doc_id", "doc")
    filename = document.get("filename", "unknown.pdf")

    for p in document.get("pages", []):
        page_number = p.get("page_number", 1)
        page_text = p.get("text", "")
        if not page_text or not page_text.strip():
            continue

        # 1. Tạo Parent Chunks (Ngữ cảnh rộng)
        parent_spans = split_text_into_spans(page_text, PARENT_CHUNK_SIZE, PARENT_CHUNK_OVERLAP)

        for p_idx, (p_start, p_end, p_text) in enumerate(parent_spans):
            parent_id = f"{doc_id}_p{page_number}_par{p_idx}"

            # 2. Tạo Child Chunks (Ý niệm ngữ nghĩa chi tiết để embedding & search)
            child_spans = split_text_into_spans(p_text, CHILD_CHUNK_SIZE, CHILD_CHUNK_OVERLAP)

            for c_idx, (c_start, c_end, c_text) in enumerate(child_spans):
                child_id = f"{parent_id}_ch{c_idx}"
                child_chunk = {
                    "chunk_id": child_id,
                    "text": c_text,                    # Dùng cho Vector Embedding & Search
                    "parent_id": parent_id,
                    "parent_text": p_text,             # Ngữ cảnh rộng nạp cho LLM
                    "document_id": doc_id,
                    "filename": filename,
                    "page_number": page_number,
                    "char_start": p_start + c_start,
                    "char_end": p_start + c_end,
                }
                child_chunks.append(child_chunk)

    return child_chunks

