from typing import List, Tuple

from backend.core.models import ChildChunkRecord, PageOrSegment, SourceType


class HierarchicalChunker:
    """Split extracted pages or audio segments into linked Parent-Child chunks."""

    def __init__(
        self,
        parent_chunk_size: int = 1500,
        parent_overlap: int = 200,
        child_chunk_size: int = 350,
        child_overlap: int = 50,
    ) -> None:
        if parent_chunk_size <= 0 or child_chunk_size <= 0:
            raise ValueError("Chunk sizes must be positive integers.")
        if not (0 <= parent_overlap < parent_chunk_size):
            raise ValueError("parent_overlap must satisfy 0 <= overlap < parent_chunk_size.")
        if not (0 <= child_overlap < child_chunk_size):
            raise ValueError("child_overlap must satisfy 0 <= overlap < child_chunk_size.")

        self.parent_chunk_size = parent_chunk_size
        self.parent_overlap = parent_overlap
        self.child_chunk_size = child_chunk_size
        self.child_overlap = child_overlap

    @staticmethod
    def split_spans(text: str, chunk_size: int, overlap: int) -> List[Tuple[int, int, str]]:
        """Split text into overlapping (start, end, slice) character spans."""
        spans: List[Tuple[int, int, str]] = []
        text_len = len(text)
        if text_len == 0:
            return spans

        start = 0
        while start < text_len:
            end = min(start + chunk_size, text_len)
            spans.append((start, end, text[start:end]))
            if end == text_len:
                break
            start = max(0, end - overlap)
        return spans

    def chunk_segments(
        self,
        document_id: str,
        filename: str,
        source_type: SourceType,
        segments: List[PageOrSegment],
    ) -> List[ChildChunkRecord]:
        """Convert normalized pages/audio segments into ChildChunkRecords linked to Parents."""
        records: List[ChildChunkRecord] = []

        for seg in segments:
            text = (seg.text or "").strip()
            if not text:
                continue

            unit_tag = (
                f"p{seg.page_number}"
                if seg.page_number is not None
                else f"seg{seg.index}"
            )
            parent_spans = self.split_spans(
                text, self.parent_chunk_size, self.parent_overlap
            )

            for p_idx, (p_start, _p_end, p_text) in enumerate(parent_spans):
                parent_id = f"{document_id}_{unit_tag}_par{p_idx}"
                child_spans = self.split_spans(
                    p_text, self.child_chunk_size, self.child_overlap
                )

                for c_idx, (c_start, c_end, c_text) in enumerate(child_spans):
                    if not c_text.strip():
                        continue
                    records.append(
                        ChildChunkRecord(
                            chunk_id=f"{parent_id}_ch{c_idx}",
                            document_id=document_id,
                            filename=filename,
                            source_type=source_type,
                            text=c_text,
                            parent_id=parent_id,
                            parent_text=p_text,
                            page_number=seg.page_number,
                            start_sec=seg.start_sec,
                            end_sec=seg.end_sec,
                            is_ocr=seg.is_ocr,
                            char_start=p_start + c_start,
                            char_end=p_start + c_end,
                        )
                    )

        return records
