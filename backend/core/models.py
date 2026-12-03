from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def format_mm_ss(seconds: float) -> str:
    """Format a non-negative duration in seconds as MM:SS."""
    total_sec = max(0, int(round(seconds)))
    minutes, secs = divmod(total_sec, 60)
    return f"{minutes:02d}:{secs:02d}"


class SourceType(str, Enum):
    PDF = "pdf"
    DOCX = "docx"
    AUDIO = "audio"


class SourceStatus(str, Enum):
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class PageOrSegment(BaseModel):
    """Normalized extracted unit from a PDF/DOCX page or an Audio transcript segment."""

    index: int
    text: str
    page_number: Optional[int] = None
    start_sec: Optional[float] = None
    end_sec: Optional[float] = None
    is_ocr: bool = False


class SourceDocument(BaseModel):
    """Metadata record for an ingested PDF, DOCX, or Audio file."""

    id: str
    filename: str
    source_type: SourceType
    status: SourceStatus = SourceStatus.PROCESSING
    file_path: str
    page_count: Optional[int] = None
    duration_sec: Optional[float] = None
    chunk_count: int = 0
    error_message: Optional[str] = None
    created_at: str = Field(default_factory=utc_now_iso)


class ChildChunkRecord(BaseModel):
    """Granular child chunk linked to its broader parent context for hierarchical RAG."""

    chunk_id: str
    document_id: str
    filename: str
    source_type: SourceType
    text: str
    parent_id: str
    parent_text: str
    page_number: Optional[int] = None
    start_sec: Optional[float] = None
    end_sec: Optional[float] = None
    is_ocr: bool = False
    char_start: int = 0
    char_end: int = 0


class RetrievedContext(BaseModel):
    """Deduplicated parent context returned by retrieval + reranking."""

    document_id: str
    filename: str
    source_type: SourceType
    parent_id: str
    text: str
    child_snippet: str
    page_number: Optional[int] = None
    start_sec: Optional[float] = None
    end_sec: Optional[float] = None
    distance: float
    rerank_score: Optional[float] = None

    @property
    def citation_label(self) -> str:
        """Human-readable citation tag with PDF/DOCX page or Audio MM:SS range."""
        if self.source_type == SourceType.AUDIO and self.start_sec is not None:
            start_lbl = format_mm_ss(self.start_sec)
            if self.end_sec is not None:
                end_lbl = format_mm_ss(self.end_sec)
                return f"[{self.filename} - {start_lbl}–{end_lbl}]"
            return f"[{self.filename} - {start_lbl}]"
        if self.page_number is not None:
            return f"[{self.filename} - Trang {self.page_number}]"
        return f"[{self.filename}]"


class ChatSession(BaseModel):
    """Conversation thread tracked in SQLite and LangGraph checkpointer."""

    id: str
    title: str
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


class ChatMessage(BaseModel):
    """Individual user or assistant message within a chat session."""

    id: str
    session_id: str
    role: str
    content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=utc_now_iso)
