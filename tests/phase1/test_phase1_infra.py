import os
from pathlib import Path

import pytest

from backend.core.config import Settings, resolve_device
from backend.core.exceptions import ConfigurationError
from backend.core.models import (
    PageOrSegment,
    RetrievedContext,
    SourceDocument,
    SourceStatus,
    SourceType,
)
from backend.infrastructure.db.sqlite_repo import SQLiteMetadataRepository
from backend.infrastructure.external.llm_provider import GroqLLMProvider
from backend.infrastructure.vector.chroma_repo import ChromaVectorRepository
from backend.infrastructure.vector.chunking import HierarchicalChunker
from backend.infrastructure.vector.embedding_provider import (
    SentenceTransformerEmbeddingProvider,
)
from backend.infrastructure.vector.reranker_provider import (
    CrossEncoderRerankerProvider,
)


def test_settings_and_citation_labels(tmp_path: Path) -> None:
    cfg = Settings(WORKSPACE_DATA_DIR=tmp_path / "ws")
    cfg.ensure_directories()

    assert cfg.chroma_dir == (tmp_path / "ws" / "chroma")
    assert cfg.sqlite_db_path == (tmp_path / "ws" / "metadata.db")
    assert cfg.chroma_dir.is_dir()
    assert cfg.uploads_dir.is_dir()
    assert cfg.exports_dir.is_dir()
    assert resolve_device("cpu") == "cpu"
    assert resolve_device("auto") in {"cpu", "cuda"}

    pdf_ctx = RetrievedContext(
        document_id="doc1",
        filename="slide.pdf",
        source_type=SourceType.PDF,
        parent_id="p1",
        text="Nội dung trang 3",
        child_snippet="Nội dung",
        page_number=3,
        distance=0.25,
    )
    assert pdf_ctx.citation_label == "[slide.pdf - Trang 3]"

    audio_ctx = RetrievedContext(
        document_id="aud1",
        filename="lecture.mp3",
        source_type=SourceType.AUDIO,
        parent_id="p2",
        text="Đoạn giảng bài",
        child_snippet="giảng bài",
        start_sec=125.0,
        end_sec=165.0,
        distance=0.31,
    )
    assert audio_ctx.citation_label == "[lecture.mp3 - 02:05–02:45]"


def test_sqlite_repository_crud_and_cascade(tmp_path: Path) -> None:
    repo = SQLiteMetadataRepository(tmp_path / "metadata.db")

    doc = SourceDocument(
        id="doc-1",
        filename="notes.pdf",
        source_type=SourceType.PDF,
        status=SourceStatus.READY,
        file_path="/tmp/notes.pdf",
        page_count=5,
        chunk_count=12,
    )
    repo.upsert_document(doc)
    fetched = repo.get_document("doc-1")
    assert fetched is not None
    assert fetched.filename == "notes.pdf"
    assert fetched.chunk_count == 12
    assert len(repo.list_documents()) == 1

    # Upsert update
    doc_updated = doc.model_copy(update={"chunk_count": 20})
    repo.upsert_document(doc_updated)
    assert repo.get_document("doc-1").chunk_count == 20

    # Sessions & messages cascade
    session = repo.create_session(title="Ôn tập RAG", session_id="sess-1")
    repo.add_message(session.id, "user", "Tóm tắt chương 1")
    repo.add_message(session.id, "assistant", "Chương 1 nói về...", {"route": "rag"})

    msgs = repo.get_messages(session.id)
    assert len(msgs) == 2
    assert msgs[1].metadata["route"] == "rag"
    assert len(repo.list_sessions()) == 1

    assert repo.delete_session(session.id) is True
    assert repo.list_sessions() == []
    assert repo.get_messages(session.id) == []

    assert repo.delete_document("doc-1") is True
    assert repo.get_document("doc-1") is None


def test_hierarchical_chunker_pdf_and_audio() -> None:
    chunker = HierarchicalChunker(
        parent_chunk_size=120,
        parent_overlap=20,
        child_chunk_size=50,
        child_overlap=10,
    )

    pdf_segments = [
        PageOrSegment(
            index=0,
            page_number=2,
            text="A" * 80 + " " + "B" * 80,
            is_ocr=True,
        )
    ]
    pdf_chunks = chunker.chunk_segments("doc-pdf", "scan.pdf", SourceType.PDF, pdf_segments)
    assert len(pdf_chunks) > 2
    assert all(c.page_number == 2 for c in pdf_chunks)
    assert all(c.is_ocr is True for c in pdf_chunks)
    assert all(c.parent_text for c in pdf_chunks)

    audio_segments = [
        PageOrSegment(
            index=0,
            start_sec=65.0,
            end_sec=95.0,
            text="Giảng viên giải thích về cơ chế Parent-Child chunking trong RAG.",
        )
    ]
    audio_chunks = chunker.chunk_segments(
        "doc-aud", "lecture.mp3", SourceType.AUDIO, audio_segments
    )
    assert len(audio_chunks) >= 1
    assert audio_chunks[0].source_type == SourceType.AUDIO
    assert audio_chunks[0].start_sec == 65.0
    assert audio_chunks[0].end_sec == 95.0
    assert audio_chunks[0].page_number is None


def test_vector_e5_reranker_end_to_end(tmp_path: Path) -> None:
    chunker = HierarchicalChunker(
        parent_chunk_size=1000,
        parent_overlap=100,
        child_chunk_size=300,
        child_overlap=40,
    )
    embedder = SentenceTransformerEmbeddingProvider(
        model_name="intfloat/multilingual-e5-small",
        device="cpu",
    )
    reranker = CrossEncoderRerankerProvider(
        model_name="cross-encoder/ms-marco-MiniLM-L-6-v2",
        device="cpu",
    )
    repo = ChromaVectorRepository(persist_dir=tmp_path / "chroma")

    try:
        rag_chunks = chunker.chunk_segments(
            document_id="doc_rag",
            filename="rag_architecture.pdf",
            source_type=SourceType.PDF,
            segments=[
                PageOrSegment(
                    index=0,
                    page_number=4,
                    text=(
                        "Kiến trúc Parent-Child trong RAG tách văn bản thành các đoạn con nhỏ (Child chunks) "
                        "để tìm kiếm vector chính xác trong ChromaDB, sau đó mở rộng ngược ra đoạn cha (Parent chunk) "
                        "chứa đầy đủ ngữ cảnh trước khi đưa vào mô hình ngôn ngữ lớn."
                    ),
                )
            ],
        )
        audio_chunks = chunker.chunk_segments(
            document_id="audio_meeting",
            filename="meeting_plan.mp3",
            source_type=SourceType.AUDIO,
            segments=[
                PageOrSegment(
                    index=0,
                    start_sec=300.0,
                    end_sec=345.0,
                    text=(
                        "Lịch họp nhóm dự án tuần này sẽ diễn ra vào sáng thứ Năm lúc 9 giờ "
                        "để rà soát tiến độ giao diện React và API FastAPI."
                    ),
                )
            ],
        )

        all_chunks = rag_chunks + audio_chunks
        embeddings = embedder.embed_documents([c.text for c in all_chunks])
        assert len(embeddings) == len(all_chunks)
        assert len(embeddings[0]) == 384

        inserted = repo.upsert_chunks(all_chunks, embeddings)
        assert inserted == len(all_chunks)
        assert repo.count() == len(all_chunks)

        # 1. Cross-source Vietnamese query should rank doc_rag #1
        results = repo.retrieve_parents(
            query="Kiến trúc Parent-Child trong RAG hoạt động thế nào?",
            embedding_provider=embedder,
            reranker=reranker,
            top_candidates=5,
            top_parents=3,
            distance_threshold=0.85,
            rerank_threshold=-10.0,
        )
        assert len(results) >= 1
        assert results[0].document_id == "doc_rag"
        assert results[0].distance < 0.85
        assert results[0].rerank_score is not None
        assert results[0].citation_label == "[rag_architecture.pdf - Trang 4]"

        # 2. Metadata filter for audio_meeting only
        filtered = repo.retrieve_parents(
            query="Lịch họp dự án tuần này khi nào?",
            embedding_provider=embedder,
            reranker=reranker,
            document_ids=["audio_meeting"],
            distance_threshold=0.85,
            rerank_threshold=-10.0,
        )
        assert len(filtered) == 1
        assert filtered[0].document_id == "audio_meeting"
        assert filtered[0].citation_label == "[meeting_plan.mp3 - 05:00–05:45]"

        # 3. Per-document deletion keeps remaining source intact
        repo.delete_by_document_id("doc_rag")
        assert repo.count() == len(audio_chunks)
        remaining = repo.retrieve_parents(
            query="Lịch họp nhóm thứ Năm",
            embedding_provider=embedder,
            reranker=None,
            distance_threshold=0.85,
        )
        assert len(remaining) == 1
        assert remaining[0].document_id == "audio_meeting"
    finally:
        repo.close()


def test_groq_llm_provider_config_and_smoke() -> None:
    empty_provider = GroqLLMProvider(api_key="")
    with pytest.raises(ConfigurationError):
        empty_provider.get_chat_model("primary")
    with pytest.raises(ConfigurationError):
        empty_provider.generate_text("hello")

    dummy_provider = GroqLLMProvider(api_key="gsk_dummy_key_for_unit_test")
    primary = dummy_provider.get_chat_model("primary")
    fast = dummy_provider.get_chat_model("fast")
    assert primary.model_name == "openai/gpt-oss-120b"
    assert fast.model_name == "openai/gpt-oss-20b"

    live_key = (os.getenv("GROQ_API_KEY") or Settings().GROQ_API_KEY).strip()
    if live_key:
        live_provider = GroqLLMProvider(api_key=live_key)
        reply = live_provider.generate_text(
            "Chỉ trả lời đúng một từ: OK",
            tier="fast",
            temperature=0.0,
            max_tokens=128,
        )
        assert len(reply) > 0


def test_groq_structured_enforces_token_floor_and_live_quiz() -> None:
    from backend.agent.state import QuizArtifact

    dummy_provider = GroqLLMProvider(
        api_key="gsk_dummy_key_for_unit_test",
        max_tokens=512,
    )
    assert dummy_provider._structured_max_tokens("primary") >= 4096
    assert dummy_provider._structured_max_tokens("fast") >= 2048

    live_key = (os.getenv("GROQ_API_KEY") or Settings().GROQ_API_KEY).strip()
    if live_key:
        live_provider = GroqLLMProvider(api_key=live_key, max_tokens=1024)
        quiz = live_provider.generate_structured(
            QuizArtifact,
            system_prompt=(
                "Tạo đúng 5 câu hỏi trắc nghiệm 4 lựa chọn (options gồm 4 đáp án, correct_index từ 0 đến 3) "
                "bằng tiếng Việt kèm giải thích chi tiết và source_citation."
            ),
            user_prompt=(
                "Yêu cầu: Tạo 5 câu trắc nghiệm ôn tập\n\n"
                "Ngữ liệu:\n[1] [slide_rag.pdf - Trang 1]\n"
                "Kiến trúc Parent-Child trong RAG chia văn bản thành Parent chunk 1500 ký tự "
                "và Child chunk 350 ký tự dùng multilingual-e5-small + CrossEncoder reranker."
            ),
            tier="primary",
        )
        assert len(quiz.questions) == 5
        assert all(len(q.options) == 4 for q in quiz.questions)
