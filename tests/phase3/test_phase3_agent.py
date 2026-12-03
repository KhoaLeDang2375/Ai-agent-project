import os
from pathlib import Path
from typing import Iterator, List, Literal, Optional, Type, TypeVar

import pytest
from docx import Document as DocxDocument
from langchain_core.messages import BaseMessage
from pydantic import BaseModel

from backend.agent.graph import WorkspaceAgentRunner
from backend.agent.state import (
    FlashcardArtifact,
    FlashcardItem,
    GeneratedReportContent,
    IntentDecision,
    OutlineSectionPlan,
    QuizArtifact,
    QuizQuestion,
    RelevanceGrade,
    ReportOutlineProposal,
)
from backend.core.config import Settings
from backend.core.models import (
    PageOrSegment,
    SourceDocument,
    SourceStatus,
    SourceType,
)
from backend.infrastructure.db.sqlite_repo import SQLiteMetadataRepository
from backend.infrastructure.external.llm_provider import GroqLLMProvider
from backend.infrastructure.external.web_search import WebSearchResult
from backend.infrastructure.parsers.report_exporter import ReportExporter, ReportSection
from backend.infrastructure.vector.chroma_repo import ChromaVectorRepository
from backend.infrastructure.vector.chunking import HierarchicalChunker
from backend.infrastructure.vector.embedding_provider import (
    SentenceTransformerEmbeddingProvider,
)

T = TypeVar("T", bound=BaseModel)


@pytest.fixture(scope="module")
def shared_embedder() -> SentenceTransformerEmbeddingProvider:
    return SentenceTransformerEmbeddingProvider(
        model_name="intfloat/multilingual-e5-small",
        device="cpu",
    )


class _StubWebSearchProvider:
    def __init__(self) -> None:
        self.queries: List[str] = []

    def search(self, query: str, max_results: int = 4) -> List[WebSearchResult]:
        self.queries.append(query)
        return [
            WebSearchResult(
                title="LangGraph Human-in-the-Loop Docs",
                url="https://langchain-ai.github.io/langgraph/",
                snippet="LangGraph uses interrupt() and Command(resume=...) with a checkpointer for HITL.",
            )
        ]


class _ScriptedAgentLLM:
    """Deterministic LLM stub driving all Phase 3 graph paths cleanly."""

    def __init__(self, force_rewrite_once: bool = False) -> None:
        self.force_rewrite_once = force_rewrite_once
        self.grade_calls = 0
        self.chat_calls: List[str] = []

    def generate_structured(
        self,
        schema: Type[T],
        system_prompt: str,
        user_prompt: str,
        tier: Literal["primary", "fast"] = "primary",
        max_tokens: Optional[int] = None,
    ) -> T:
        if schema is IntentDecision:
            q_line = user_prompt.split("Câu hỏi hiện tại:")[-1].strip()
            q_lower = q_line.lower()
            if "báo cáo" in q_lower or "report" in q_lower:
                return IntentDecision(
                    intent="report_generation",
                    export_format="docx",
                    standalone_query=q_line,
                )
            if "trắc nghiệm" in q_lower or "quiz" in q_lower:
                return IntentDecision(
                    intent="study_kit",
                    artifact_type="quiz",
                    item_count=3,
                    standalone_query="Parent-Child RAG và LangGraph",
                )
            if "flashcard" in q_lower:
                return IntentDecision(
                    intent="study_kit",
                    artifact_type="flashcards",
                    item_count=2,
                    standalone_query="Parent-Child RAG",
                )
            if "so sánh" in q_lower or "đối chiếu" in q_lower:
                return IntentDecision(
                    intent="cross_compare",
                    standalone_query="So sánh Parent-Child RAG và Human-in-the-Loop giữa tài liệu và bài giảng",
                )
            if "chào" in q_lower and len(q_lower) < 30:
                return IntentDecision(
                    intent="general_chat",
                    standalone_query=q_line,
                )
            return IntentDecision(
                intent="knowledge_qa",
                standalone_query=q_line,
            )

        if schema is RelevanceGrade:
            self.grade_calls += 1
            if self.force_rewrite_once and self.grade_calls == 1:
                return RelevanceGrade(
                    is_relevant=False,
                    needs_web_fallback=False,
                    rewritten_query="Parent-Child chunking ChromaDB RAG",
                )
            if self.force_rewrite_once and self.grade_calls >= 2:
                return RelevanceGrade(
                    is_relevant=False,
                    needs_web_fallback=True,
                    rewritten_query="",
                )
            return RelevanceGrade(is_relevant=True, needs_web_fallback=False)

        if schema is QuizArtifact:
            return QuizArtifact(
                title="Ôn tập Kiến trúc RAG & LangGraph",
                questions=[
                    QuizQuestion(
                        question=f"Câu hỏi {idx}: Vai trò của Child chunk trong RAG là gì?",
                        options=[
                            "Tìm kiếm vector chính xác",
                            "Thay thế cơ sở dữ liệu SQL",
                            "Nén ảnh OCR",
                            "Tạo token Groq",
                        ],
                        correct_index=0,
                        explanation="Child chunk nhỏ giúp vector search bám sát ý nghĩa chi tiết.",
                        source_citation="[slide_rag.pdf - Trang 3]",
                    )
                    for idx in range(1, 4)
                ],
            )

        if schema is FlashcardArtifact:
            return FlashcardArtifact(
                title="Flashcards RAG",
                cards=[
                    FlashcardItem(
                        front="Parent-Child Chunking là gì?",
                        back="Tìm trên Child chunk nhỏ, nạp Parent chunk lớn cho LLM.",
                        source_citation="[slide_rag.pdf - Trang 3]",
                    ),
                    FlashcardItem(
                        front="Human-in-the-Loop trong LangGraph dùng gì?",
                        back="Dùng interrupt() để tạm dừng và Command(resume=...) để chạy tiếp.",
                        source_citation="[buoi_giang.mp3 - 02:10–03:00]",
                    ),
                ],
            )

        if schema is ReportOutlineProposal:
            return ReportOutlineProposal(
                title="Báo cáo Tổng hợp Kiến trúc RAG & Agent",
                export_format="docx",
                sections=[
                    OutlineSectionPlan(
                        heading="1. Kiến trúc Parent-Child RAG",
                        key_points=["Child chunking", "Parent expansion"],
                    ),
                    OutlineSectionPlan(
                        heading="2. Điều phối LangGraph & HITL",
                        key_points=["StateGraph", "interrupt và resume"],
                    ),
                ],
            )

        if schema is GeneratedReportContent:
            return GeneratedReportContent(
                title="Báo cáo Tổng hợp (Đã duyệt & Chỉnh sửa)",
                executive_summary="Báo cáo tổng hợp kiến thức từ slide PDF và ghi âm bài giảng.",
                sections=[
                    ReportSection(
                        heading="1. Kiến trúc Parent-Child RAG",
                        content="Tìm kiếm trên Child chunks và mở rộng Parent context [slide_rag.pdf - Trang 3].",
                    ),
                    ReportSection(
                        heading="2. Điều phối LangGraph HITL",
                        content="Dùng interrupt() duyệt dàn ý trước khi xuất file [buoi_giang.mp3 - 02:10–03:00].",
                    ),
                    ReportSection(
                        heading="3. Kết luận & Khuyến nghị",
                        content="Phù hợp cho Personal Portfolio Agent chạy mượt trên Groq và Kaggle.",
                    ),
                ],
            )

        raise AssertionError(f"Unexpected schema requested: {schema}")

    def generate_chat(
        self,
        messages: List[BaseMessage],
        tier: Literal["primary", "fast"] = "primary",
        temperature: Optional[float] = None,
    ) -> str:
        joined = "\n".join(str(m.content) for m in messages)
        self.chat_calls.append(joined)
        if "=== [Nguồn Web mở rộng] ===" in joined:
            return (
                "Theo [slide_rag.pdf - Trang 3] và [Nguồn Web mở rộng] "
                "(LangGraph Human-in-the-Loop Docs), hệ thống kết hợp RAG và HITL."
            )
        if "[buoi_giang.mp3 - 02:10–03:00]" in joined and "[slide_rag.pdf - Trang 3]" in joined:
            return (
                "Đối chiếu: [slide_rag.pdf - Trang 3] trình bày Parent-Child RAG, "
                "còn [buoi_giang.mp3 - 02:10–03:00] nhấn mạnh LangGraph Human-in-the-Loop."
            )
        if "[slide_rag.pdf - Trang 3]" in joined:
            return "Theo [slide_rag.pdf - Trang 3], kiến trúc Parent-Child tìm theo Child chunk và nạp Parent chunk."
        return "Xin chào! Tôi có thể giúp bạn tra cứu tài liệu và ghi âm."

    def stream_chat(
        self,
        messages: List[BaseMessage],
        tier: Literal["primary", "fast"] = "primary",
        temperature: Optional[float] = None,
    ) -> Iterator[str]:
        yield self.generate_chat(messages, tier=tier, temperature=temperature)


def _seed_workspace(
    tmp_path: Path,
    embedder: SentenceTransformerEmbeddingProvider,
    llm: _ScriptedAgentLLM,
    web_search: Optional[_StubWebSearchProvider] = None,
) -> WorkspaceAgentRunner:
    cfg = Settings(WORKSPACE_DATA_DIR=tmp_path / "ws")
    cfg.DISTANCE_THRESHOLD = 0.85
    cfg.RERANK_SCORE_THRESHOLD = -10.0
    cfg.ensure_directories()

    sqlite_repo = SQLiteMetadataRepository(cfg.sqlite_db_path)
    chroma_repo = ChromaVectorRepository(cfg.chroma_dir)
    chunker = HierarchicalChunker()

    sqlite_repo.upsert_document(
        SourceDocument(
            id="doc_pdf_1",
            filename="slide_rag.pdf",
            source_type=SourceType.PDF,
            status=SourceStatus.READY,
            file_path=str(tmp_path / "slide_rag.pdf"),
            page_count=5,
            chunk_count=1,
        )
    )
    sqlite_repo.upsert_document(
        SourceDocument(
            id="doc_audio_1",
            filename="buoi_giang.mp3",
            source_type=SourceType.AUDIO,
            status=SourceStatus.READY,
            file_path=str(tmp_path / "buoi_giang.mp3"),
            duration_sec=300.0,
            chunk_count=1,
        )
    )

    chunks = chunker.chunk_segments(
        "doc_pdf_1",
        "slide_rag.pdf",
        SourceType.PDF,
        [
            PageOrSegment(
                index=0,
                page_number=3,
                text=(
                    "Kiến trúc Parent-Child chunking trong RAG tách văn bản thành các Child chunks nhỏ "
                    "để tìm kiếm vector ChromaDB chính xác, sau đó mở rộng sang Parent chunk đầy đủ."
                ),
            )
        ],
    ) + chunker.chunk_segments(
        "doc_audio_1",
        "buoi_giang.mp3",
        SourceType.AUDIO,
        [
            PageOrSegment(
                index=0,
                start_sec=130.0,
                end_sec=180.0,
                text=(
                    "Trong buổi giảng hôm nay, giảng viên nhấn mạnh cơ chế Human-in-the-Loop của LangGraph "
                    "dùng hàm interrupt để tạm dừng cho người dùng duyệt dàn ý trước khi xuất báo cáo."
                ),
            )
        ],
    )
    vectors = embedder.embed_documents([c.text for c in chunks])
    chroma_repo.upsert_chunks(chunks, vectors)

    return WorkspaceAgentRunner(
        llm=llm,
        sqlite_repo=sqlite_repo,
        chroma_repo=chroma_repo,
        embedding_provider=embedder,
        reranker_provider=None,
        web_search_provider=web_search or _StubWebSearchProvider(),
        report_exporter=ReportExporter(cfg.exports_dir),
        checkpoint_db_path=cfg.resolved_workspace_dir / "checkpoints.db",
        settings=cfg,
    )


def test_multiturn_rag_memory_and_citations(
    tmp_path: Path, shared_embedder: SentenceTransformerEmbeddingProvider
) -> None:
    llm = _ScriptedAgentLLM()
    runner = _seed_workspace(tmp_path, shared_embedder, llm)
    try:
        res1 = runner.invoke_turn("sess-memory", "Kiến trúc Parent-Child trong RAG hoạt động thế nào?")
        assert res1["status"] == "completed"
        assert res1["intent"] == "knowledge_qa"
        assert "[slide_rag.pdf - Trang 3]" in res1["answer"]
        assert any(c["citation_label"] == "[slide_rag.pdf - Trang 3]" for c in res1["citations"])

        res2 = runner.invoke_turn("sess-memory", "Chào bạn nhé")
        assert res2["status"] == "completed"
        assert res2["intent"] == "general_chat"

        persisted = runner.get_session_messages("sess-memory")
        assert len(persisted) >= 4
    finally:
        runner.close()


def test_self_corrective_rewrite_and_web_fallback(
    tmp_path: Path, shared_embedder: SentenceTransformerEmbeddingProvider
) -> None:
    llm = _ScriptedAgentLLM(force_rewrite_once=True)
    web = _StubWebSearchProvider()
    runner = _seed_workspace(tmp_path, shared_embedder, llm, web_search=web)
    try:
        res = runner.invoke_turn("sess-rewrite", "Giải thích cơ chế RAG và LangGraph HITL")
        assert res["status"] == "completed"
        assert llm.grade_calls == 2  # Bounded to exactly 1 rewrite loop
        assert any(step.startswith("Viết lại truy vấn:") for step in res["agent_steps"])
        assert len(web.queries) == 1
        assert len(res["web_results"]) == 1
        assert "[Nguồn Web mở rộng]" in res["answer"]
    finally:
        runner.close()


def test_cross_compare_pdf_and_audio(
    tmp_path: Path, shared_embedder: SentenceTransformerEmbeddingProvider
) -> None:
    llm = _ScriptedAgentLLM()
    runner = _seed_workspace(tmp_path, shared_embedder, llm)
    try:
        res = runner.invoke_turn(
            "sess-compare",
            "So sánh nội dung trong slide PDF và file ghi âm bài giảng",
        )
        assert res["status"] == "completed"
        assert res["intent"] == "cross_compare"
        doc_ids = {c["document_id"] for c in res["citations"]}
        assert doc_ids == {"doc_pdf_1", "doc_audio_1"}
        assert "[slide_rag.pdf - Trang 3]" in res["answer"]
        assert "[buoi_giang.mp3 - 02:10–03:00]" in res["answer"]
    finally:
        runner.close()


def test_structured_quiz_artifact_generation(
    tmp_path: Path, shared_embedder: SentenceTransformerEmbeddingProvider
) -> None:
    llm = _ScriptedAgentLLM()
    runner = _seed_workspace(tmp_path, shared_embedder, llm)
    try:
        res = runner.invoke_turn("sess-quiz", "Tạo 3 câu trắc nghiệm ôn tập RAG và LangGraph")
        assert res["status"] == "completed"
        assert res["intent"] == "study_kit"
        artifact = res["study_artifact"]
        assert artifact is not None
        assert artifact["artifact_type"] == "quiz"
        assert len(artifact["questions"]) == 3
        assert 0 <= artifact["questions"][0]["correct_index"] <= 3
        assert artifact["questions"][0]["explanation"]
    finally:
        runner.close()


def test_hitl_interrupt_resume_and_docx_export(
    tmp_path: Path, shared_embedder: SentenceTransformerEmbeddingProvider
) -> None:
    llm = _ScriptedAgentLLM()
    runner = _seed_workspace(tmp_path, shared_embedder, llm)
    try:
        paused = runner.invoke_turn(
            "sess-report",
            "Hãy lập báo cáo tổng hợp về kiến trúc RAG và LangGraph",
        )
        assert paused["status"] == "interrupted"
        assert paused["interrupt"]["type"] == "outline_approval"
        proposed_outline = paused["interrupt"]["outline"]
        assert len(proposed_outline["sections"]) == 2

        edited_outline = dict(proposed_outline)
        edited_outline["title"] = "Báo cáo Tổng hợp (Đã duyệt & Chỉnh sửa)"
        edited_outline["sections"] = [
            *proposed_outline["sections"],
            {"heading": "3. Kết luận & Khuyến nghị", "key_points": ["Triển khai Kaggle"]},
        ]

        resumed = runner.resume_turn(
            "sess-report",
            {
                "approved": True,
                "outline": edited_outline,
                "feedback": "Bổ sung phần kết luận",
            },
        )
        assert resumed["status"] == "completed"
        exported = resumed["exported_report"]
        assert exported is not None
        assert exported["format"] == "docx"

        docx_path = Path(exported["file_path"])
        assert docx_path.is_file()
        word_doc = DocxDocument(str(docx_path))
        full_text = "\n".join(p.text for p in word_doc.paragraphs)
        assert "Báo cáo Tổng hợp (Đã duyệt & Chỉnh sửa)" in full_text
        assert "3. Kết luận & Khuyến nghị" in full_text
        assert "[slide_rag.pdf - Trang 3]" in full_text
    finally:
        runner.close()


def test_optional_live_groq_structured_smoke() -> None:
    live_key = (os.getenv("GROQ_API_KEY") or Settings().GROQ_API_KEY).strip()
    if not live_key:
        pytest.skip("GROQ_API_KEY not set; skipping live Groq structured smoke test.")
    provider = GroqLLMProvider(api_key=live_key)
    decision = provider.generate_structured(
        IntentDecision,
        system_prompt="Phân loại câu hỏi người dùng.",
        user_prompt="Chào bạn, hôm nay bạn khỏe không?",
        tier="fast",
    )
    assert decision.intent == "general_chat"
