import json
import math
import struct
import wave
from pathlib import Path
from typing import Dict, List, Optional

import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient

from backend.agent.graph import WorkspaceAgentRunner
from backend.api.dependencies import WorkspaceContainer
from backend.core.config import Settings
from backend.infrastructure.db.sqlite_repo import SQLiteMetadataRepository
from backend.infrastructure.external.web_search import WebSearchResult
from backend.infrastructure.parsers.document_parser import HybridDocumentParser
from backend.infrastructure.parsers.ocr_engine import EasyOCREngine
from backend.infrastructure.parsers.report_exporter import ReportExporter
from backend.infrastructure.parsers.whisper_stt import (
    DualModeWhisperTranscriber,
    TranscriptResult,
)
from backend.infrastructure.vector.chroma_repo import ChromaVectorRepository
from backend.infrastructure.vector.chunking import HierarchicalChunker
from backend.infrastructure.vector.embedding_provider import (
    SentenceTransformerEmbeddingProvider,
)
from backend.main import create_app
from backend.services.ingestion_service import IngestionService
from backend.services.workspace_service import WorkspaceService
from tests.phase3.test_phase3_agent import _ScriptedAgentLLM


@pytest.fixture(scope="module")
def shared_embedder() -> SentenceTransformerEmbeddingProvider:
    return SentenceTransformerEmbeddingProvider(
        model_name="intfloat/multilingual-e5-small",
        device="cpu",
    )


class _StubWebSearch:
    def search(self, query: str, max_results: int = 4) -> List[WebSearchResult]:
        return []


class _StubVoiceTranscriber(DualModeWhisperTranscriber):
    def __init__(self) -> None:
        super().__init__(provider="local", local_model_name="tiny", device="cpu")

    def transcribe_file(
        self, file_path: Path, language: Optional[str] = "vi"
    ) -> TranscriptResult:
        from backend.core.models import PageOrSegment

        text = "Xin chào, hãy tóm tắt kiến trúc Parent-Child RAG giúp tôi."
        return TranscriptResult(
            full_text=text,
            segments=[
                PageOrSegment(
                    index=0,
                    text=text,
                    start_sec=0.0,
                    end_sec=4.2,
                    is_ocr=False,
                )
            ],
            duration_sec=4.2,
            provider_used="stub:whisper",
        )


def _build_test_client(
    tmp_path: Path,
    embedder: SentenceTransformerEmbeddingProvider,
) -> TestClient:
    cfg = Settings(
        WORKSPACE_DATA_DIR=tmp_path / "ws",
        GROQ_API_KEY="gsk_test_dummy",
    )
    cfg.DISTANCE_THRESHOLD = 0.85
    cfg.RERANK_SCORE_THRESHOLD = -10.0
    cfg.ensure_directories()

    sqlite_repo = SQLiteMetadataRepository(cfg.sqlite_db_path)
    chroma_repo = ChromaVectorRepository(cfg.chroma_dir)
    chunker = HierarchicalChunker()
    ocr_engine = EasyOCREngine(languages=["vi", "en"], device="cpu")
    document_parser = HybridDocumentParser(ocr_engine=None)
    transcriber = _StubVoiceTranscriber()

    ingestion_service = IngestionService(
        sqlite_repo=sqlite_repo,
        chroma_repo=chroma_repo,
        embedding_provider=embedder,
        chunker=chunker,
        document_parser=document_parser,
        transcriber=transcriber,
        uploads_dir=cfg.uploads_dir,
        max_upload_size_mb=cfg.MAX_UPLOAD_SIZE_MB,
    )
    agent_runner = WorkspaceAgentRunner(
        llm=_ScriptedAgentLLM(),
        sqlite_repo=sqlite_repo,
        chroma_repo=chroma_repo,
        embedding_provider=embedder,
        reranker_provider=None,
        web_search_provider=_StubWebSearch(),
        report_exporter=ReportExporter(cfg.exports_dir),
        checkpoint_db_path=cfg.resolved_workspace_dir / "checkpoints.db",
        settings=cfg,
    )
    workspace_service = WorkspaceService(
        sqlite_repo=sqlite_repo,
        chroma_repo=chroma_repo,
        ingestion_service=ingestion_service,
        agent_runner=agent_runner,
        transcriber=transcriber,
        exports_dir=cfg.exports_dir,
    )
    container = WorkspaceContainer(
        settings=cfg,
        sqlite_repo=sqlite_repo,
        chroma_repo=chroma_repo,
        embedding_provider=embedder,
        reranker_provider=None,
        ocr_engine=ocr_engine,
        document_parser=document_parser,
        transcriber=transcriber,
        ingestion_service=ingestion_service,
        agent_runner=agent_runner,
        workspace_service=workspace_service,
    )
    app = create_app(settings=cfg, container=container)
    return TestClient(app)


def _create_sample_docx(path: Path) -> None:
    doc = DocxDocument()
    doc.add_heading("Tài liệu Kiến trúc RAG", level=1)
    doc.add_paragraph(
        "Kiến trúc Parent-Child chunking trong RAG tách văn bản thành Child chunks nhỏ "
        "để tìm kiếm vector chính xác rồi mở rộng Parent chunk."
    )
    doc.save(str(path))


def _create_sample_wav(path: Path) -> None:
    sample_rate = 16000
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(int(sample_rate * 0.5)):
            sample = int(1000 * math.sin(2.0 * math.pi * 440.0 * i / sample_rate))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))


def _parse_sse_events(raw_text: str) -> List[Dict]:
    events: List[Dict] = []
    for block in raw_text.strip().split("\n\n"):
        if not block.strip():
            continue
        event_name = "message"
        data_lines: List[str] = []
        for line in block.splitlines():
            if line.startswith("event:"):
                event_name = line[len("event:") :].strip()
            elif line.startswith("data:"):
                data_lines.append(line[len("data:") :].strip())
        if data_lines:
            events.append(
                {
                    "event": event_name,
                    "data": json.loads("\n".join(data_lines)),
                }
            )
    return events


def test_health_and_openapi_contract(
    tmp_path: Path, shared_embedder: SentenceTransformerEmbeddingProvider
) -> None:
    with _build_test_client(tmp_path, shared_embedder) as client:
        res = client.get("/api/v1/health", headers={"X-Request-ID": "req-test-123"})
        assert res.status_code == 200
        assert res.headers["X-Request-ID"] == "req-test-123"
        body = res.json()
        assert body["status"] == "ok"
        assert body["groq_configured"] is True
        assert body["embedding_model"] == "intfloat/multilingual-e5-small"

        openapi = client.get("/openapi.json")
        assert openapi.status_code == 200
        paths = openapi.json()["paths"]
        for expected_path in (
            "/api/v1/health",
            "/api/v1/sources/upload",
            "/api/v1/audio/transcribe",
            "/api/v1/chat",
            "/api/v1/chat/stream",
            "/api/v1/chat/resume",
            "/api/v1/exports/{filename}",
        ):
            assert expected_path in paths


def test_sources_upload_list_get_delete_and_validation(
    tmp_path: Path, shared_embedder: SentenceTransformerEmbeddingProvider
) -> None:
    docx_file = tmp_path / "rag_guide.docx"
    _create_sample_docx(docx_file)

    with _build_test_client(tmp_path, shared_embedder) as client:
        # Unsupported media -> 415
        bad_res = client.post(
            "/api/v1/sources/upload",
            files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
        )
        assert bad_res.status_code == 415
        assert bad_res.json()["error_code"] == "unsupported_media_type"

        # Valid DOCX -> 201
        with open(docx_file, "rb") as fh:
            up_res = client.post(
                "/api/v1/sources/upload",
                files={
                    "file": (
                        "rag_guide.docx",
                        fh,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )
        assert up_res.status_code == 201
        doc = up_res.json()
        doc_id = doc["id"]
        assert doc["status"] == "ready"
        assert doc["chunk_count"] >= 1

        list_res = client.get("/api/v1/sources")
        assert list_res.status_code == 200
        assert len(list_res.json()["items"]) == 1
        assert list_res.json()["total_chunks"] == doc["chunk_count"]

        get_res = client.get(f"/api/v1/sources/{doc_id}")
        assert get_res.status_code == 200
        assert get_res.json()["filename"] == "rag_guide.docx"

        del_res = client.delete(f"/api/v1/sources/{doc_id}")
        assert del_res.status_code == 200
        assert del_res.json()["deleted"] is True

        missing_res = client.get(f"/api/v1/sources/{doc_id}")
        assert missing_res.status_code == 404
        assert missing_res.json()["error_code"] == "not_found"


def test_audio_transcribe_endpoint(
    tmp_path: Path, shared_embedder: SentenceTransformerEmbeddingProvider
) -> None:
    wav_file = tmp_path / "voice.wav"
    _create_sample_wav(wav_file)

    with _build_test_client(tmp_path, shared_embedder) as client:
        bad = client.post(
            "/api/v1/audio/transcribe",
            files={"file": ("notes.pdf", b"%PDF", "application/pdf")},
        )
        assert bad.status_code == 415

        with open(wav_file, "rb") as fh:
            ok = client.post(
                "/api/v1/audio/transcribe",
                files={"file": ("voice.wav", fh, "audio/wav")},
                data={"language": "vi"},
            )
        assert ok.status_code == 200
        payload = ok.json()
        assert "Parent-Child RAG" in payload["text"]
        assert payload["duration_sec"] > 0


def test_chat_sessions_sse_stream_and_hitl_export_download(
    tmp_path: Path, shared_embedder: SentenceTransformerEmbeddingProvider
) -> None:
    docx_file = tmp_path / "slide_rag.docx"
    _create_sample_docx(docx_file)

    with _build_test_client(tmp_path, shared_embedder) as client:
        with open(docx_file, "rb") as fh:
            up = client.post(
                "/api/v1/sources/upload",
                files={"file": ("slide_rag.docx", fh, "application/octet-stream")},
            )
        assert up.status_code == 201

        # 1. Non-streaming chat with auto-session creation + Quiz artifact
        quiz_res = client.post(
            "/api/v1/chat",
            json={"message": "Tạo 3 câu trắc nghiệm ôn tập RAG"},
        )
        assert quiz_res.status_code == 200
        quiz_body = quiz_res.json()
        session_id = quiz_body["session_id"]
        assert quiz_body["status"] == "completed"
        assert quiz_body["study_artifact"]["artifact_type"] == "quiz"
        assert len(quiz_body["study_artifact"]["questions"]) == 3

        # 2. Check session & persisted messages metadata
        msgs_res = client.get(f"/api/v1/sessions/{session_id}/messages")
        assert msgs_res.status_code == 200
        msgs = msgs_res.json()["messages"]
        assert len(msgs) == 2
        assert msgs[1]["metadata"]["study_artifact"]["artifact_type"] == "quiz"

        # 3. SSE streaming turn
        with client.stream(
            "POST",
            "/api/v1/chat/stream",
            json={"session_id": session_id, "message": "Chào bạn nhé"},
        ) as stream_res:
            assert stream_res.status_code == 200
            raw_sse = "".join(stream_res.iter_text())

        events = _parse_sse_events(raw_sse)
        event_names = [e["event"] for e in events]
        assert event_names[0] == "session"
        assert "step" in event_names
        assert "token" in event_names
        assert event_names[-1] == "complete"
        streamed_text = "".join(
            e["data"]["delta"] for e in events if e["event"] == "token"
        )
        assert streamed_text == events[-1]["data"]["answer"]

        # 4. Human-in-the-Loop report generation -> resume -> download DOCX
        paused_res = client.post(
            "/api/v1/chat",
            json={
                "session_id": session_id,
                "message": "Hãy lập báo cáo tổng hợp về kiến trúc RAG",
            },
        )
        assert paused_res.status_code == 200
        paused_body = paused_res.json()
        assert paused_body["status"] == "interrupted"
        assert paused_body["interrupt"]["type"] == "outline_approval"

        proposed_outline = paused_body["interrupt"]["outline"]
        resumed_res = client.post(
            "/api/v1/chat/resume",
            json={
                "session_id": session_id,
                "approved": True,
                "outline": proposed_outline,
                "feedback": "Giữ nguyên cấu trúc rõ ràng",
            },
        )
        assert resumed_res.status_code == 200
        resumed_body = resumed_res.json()
        assert resumed_body["status"] == "completed"
        exported = resumed_body["exported_report"]
        assert exported is not None
        download_url = exported["download_url"]
        assert download_url.startswith("/api/v1/exports/")

        dl_res = client.get(download_url)
        assert dl_res.status_code == 200
        assert len(dl_res.content) > 1000
        assert (
            "wordprocessingml" in dl_res.headers["content-type"]
        )

        # 5. Path traversal protection & session deletion
        traversal = client.get("/api/v1/exports/..%2Fmetadata.db")
        assert traversal.status_code == 404

        del_sess = client.delete(f"/api/v1/sessions/{session_id}")
        assert del_sess.status_code == 200
        assert client.get(f"/api/v1/sessions/{session_id}/messages").status_code == 404
