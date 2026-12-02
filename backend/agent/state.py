from typing import Annotated, Any, Dict, List, Literal, Optional, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field

from backend.infrastructure.parsers.report_exporter import ReportSection


class IntentDecision(BaseModel):
    """Structured routing decision emitted by the Supervisor/Intent Router node."""

    intent: Literal[
        "general_chat",
        "knowledge_qa",
        "cross_compare",
        "study_kit",
        "report_generation",
    ]
    artifact_type: Optional[Literal["quiz", "flashcards"]] = None
    item_count: int = Field(default=5, ge=1, le=15)
    export_format: Literal["docx", "md"] = "docx"
    target_filenames: List[str] = Field(default_factory=list)
    needs_web_search: bool = False
    standalone_query: str


class RelevanceGrade(BaseModel):
    """Relevance assessment for retrieved contexts with optional query rewrite."""

    is_relevant: bool
    needs_web_fallback: bool = False
    rewritten_query: str = ""


class QuizQuestion(BaseModel):
    """Single multiple-choice quiz question grounded in workspace sources."""

    question: str
    options: List[str] = Field(min_length=2, max_length=6)
    correct_index: int = Field(ge=0, le=5)
    explanation: str
    source_citation: str = ""


class QuizArtifact(BaseModel):
    """Interactive quiz deck rendered by the React frontend."""

    artifact_type: Literal["quiz"] = "quiz"
    title: str
    questions: List[QuizQuestion]


class FlashcardItem(BaseModel):
    """Single study flashcard with front prompt, back answer, and source citation."""

    front: str
    back: str
    hint: Optional[str] = None
    source_citation: str = ""


class FlashcardArtifact(BaseModel):
    """Interactive flashcard deck rendered by the React frontend."""

    artifact_type: Literal["flashcards"] = "flashcards"
    title: str
    cards: List[FlashcardItem]


class OutlineSectionPlan(BaseModel):
    """Single planned section inside a Human-in-the-Loop report outline."""

    heading: str
    key_points: List[str] = Field(default_factory=list)


class ReportOutlineProposal(BaseModel):
    """Report outline proposed for user approval before full generation."""

    title: str
    sections: List[OutlineSectionPlan]
    export_format: Literal["docx", "md"] = "docx"


class GeneratedReportContent(BaseModel):
    """Full synthesized report content exported to DOCX or Markdown."""

    title: str
    executive_summary: str
    sections: List[ReportSection]


class WorkspaceAgentState(TypedDict, total=False):
    """Persistent LangGraph state across multi-turn sessions."""

    messages: Annotated[List[BaseMessage], add_messages]
    user_query: str
    intent: str
    artifact_type: Optional[str]
    item_count: int
    export_format: str
    active_query: str
    target_document_ids: List[str]
    needs_web_search: bool
    rewrite_count: int
    retrieved_contexts: List[Dict[str, Any]]
    web_results: List[Dict[str, Any]]
    study_artifact: Optional[Dict[str, Any]]
    report_outline: Optional[Dict[str, Any]]
    outline_approved: bool
    outline_feedback: str
    exported_report: Optional[Dict[str, Any]]
    agent_steps: List[str]
    final_answer: str
