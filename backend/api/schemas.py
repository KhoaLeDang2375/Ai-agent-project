from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from backend.core.models import ChatMessage, SourceDocument


class ErrorResponse(BaseModel):
    """Standardized API error payload."""

    error_code: str
    message: str
    request_id: Optional[str] = None


class HealthResponse(BaseModel):
    """Service health and configuration readiness snapshot."""

    status: Literal["ok"] = "ok"
    groq_configured: bool
    stt_provider: str
    embedding_model: str
    ready_sources: int
    indexed_chunks: int


class SourceListResponse(BaseModel):
    """List of ingested sources and total indexed vector chunks."""

    items: List[SourceDocument]
    total_chunks: int


class DeleteResponse(BaseModel):
    """Deletion confirmation payload."""

    deleted: bool
    id: str


class AudioTranscribeResponse(BaseModel):
    """Result from short voice-to-chat transcription."""

    text: str
    duration_sec: float
    provider_used: str


class CreateSessionRequest(BaseModel):
    """Request body for creating a new conversation session."""

    title: str = Field(default="Cuộc trò chuyện mới", min_length=1, max_length=200)


class SessionMessagesResponse(BaseModel):
    """Full persisted message history for a chat session."""

    session_id: str
    messages: List[ChatMessage]


class ChatTurnRequest(BaseModel):
    """User message turn submitted to the LangGraph agent."""

    message: str = Field(..., min_length=1, max_length=8000)
    session_id: Optional[str] = None


class ResumeTurnRequest(BaseModel):
    """Human-in-the-Loop approval or edit decision to resume an interrupted turn."""

    session_id: str = Field(..., min_length=1)
    approved: bool = True
    outline: Optional[Dict[str, Any]] = None
    feedback: str = ""


class ChatTurnResponse(BaseModel):
    """Structured response from an agent turn or HITL resume."""

    status: Literal["completed", "interrupted"]
    session_id: str
    intent: Optional[str] = None
    answer: str = ""
    citations: List[Dict[str, Any]] = Field(default_factory=list)
    web_results: List[Dict[str, Any]] = Field(default_factory=list)
    study_artifact: Optional[Dict[str, Any]] = None
    exported_report: Optional[Dict[str, Any]] = None
    interrupt: Optional[Dict[str, Any]] = None
    agent_steps: List[str] = Field(default_factory=list)
