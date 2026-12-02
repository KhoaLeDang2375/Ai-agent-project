import asyncio
import math
import struct
import wave
from pathlib import Path
from typing import Optional

import fitz
import pytest
from docx import Document as DocxDocument
from PIL import Image, ImageDraw, ImageFont

from backend.core.exceptions import (
    DocumentParsingError,
    UnsupportedMediaTypeError,
)
from backend.core.models import PageOrSegment, SourceStatus, SourceType
from backend.infrastructure.db.sqlite_repo import SQLiteMetadataRepository
from backend.infrastructure.parsers.document_parser import HybridDocumentParser
from backend.infrastructure.parsers.ocr_engine import EasyOCREngine
from backend.infrastructure.parsers.whisper_stt import (
    DualModeWhisperTranscriber,
    RawTranscriptUtterance,
    TranscriptResult,
    merge_utterances_into_segments,
)
from backend.infrastructure.vector.chroma_repo import ChromaVectorRepository
from backend.infrastructure.vector.chunking import HierarchicalChunker
from backend.infrastructure.vector.embedding_provider import (
    SentenceTransformerEmbeddingProvider,
)
from backend.services.ingestion_service import IngestionService


@pytest.fixture(scope="module")
def shared_embedder() -> SentenceTransformerEmbeddingProvider:
    return SentenceTransformerEmbeddingProvider(
        model_name="intfloat/multilingual-e5-small",
        device="cpu",
    )


class _StubTranscriber:
    """Deterministic STT stub for testing full audio ingestion & timestamp citations."""

    def transcribe_file(
        self, file_path: Path, language: Optional[str] = "vi"
    ) -> TranscriptResult:
        text = (
            "Trong bài giảng hôm nay chúng ta tìm hiểu về LangGraph và cơ chế "
            "Human-in-the-Loop cho phép tạm dừng để người dùng duyệt dàn ý."
        )
        return TranscriptResult(
            full_text=text,
            segments=[
                PageOrSegment(
                    index=0,
                    text=text,
                    start_sec=70.0,
                    end_sec=125.0,
                    is_ocr=False,
                )
            ],
            duration_sec=130.0,
            provider_used="stub",
        )

    def transcribe_short_audio(
        self, file_path: Path, language: Optional[str] = "vi"
    ) -> str:
        return "LangGraph Human in the Loop"


def _build_service(
    tmp_path: Path,
    embedder: SentenceTransformerEmbeddingProvider,
    ocr_engine=None,
    transcriber=None,
) -> tuple[IngestionService, SQLiteMetadataRepository, ChromaVectorRepository]:
    sqlite_repo = SQLiteMetadataRepository(tmp_path / "metadata.db")
    chroma_repo = ChromaVectorRepository(tmp_path / "chroma")
    chunker = HierarchicalChunker()
    parser = HybridDocumentParser(
        ocr_engine=ocr_engine,
        min_text_chars_per_page=50,
        render_dpi=200,
    )
    service = IngestionService(
        sqlite_repo=sqlite_repo,
        chroma_repo=chroma_repo,
        embedding_provider=embedder,
        chunker=chunker,
        document_parser=parser,
        transcriber=transcriber or _StubTranscriber(),
        uploads_dir=tmp_path / "uploads",
        max_upload_size_mb=50,
    )
    return service, sqlite_repo, chroma_repo


def test_digital_pdf_ingestion_real_file(
    tmp_path: Path, shared_embedder: SentenceTransformerEmbeddingProvider
) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    local_sample = repo_root / "data" / "raw_pdfs" / "BT1_GiaiQuyetVanDe.pdf"
    if local_sample.is_file():
        pdf_path = local_sample
    else:
        pdf_path = tmp_path / "sample_digital.pdf"
        with fitz.open() as pdf_doc:
            p1 = pdf_doc.new_page()
            p1.insert_text(
                (72, 72),
                "He thong AI Agent su dung LangGraph va ChromaDB de tra cuu tai lieu PDF.",
                fontsize=12,
            )
            p2 = pdf_doc.new_page()
            p2.insert_text(
                (72, 72),
                "Kien truc Parent-Child giup bao toan ngu canh khi phan hoi cau hoi.",
                fontsize=12,
            )
            pdf_doc.save(str(pdf_path))

    service, sqlite_repo, chroma_repo = _build_service(tmp_path, shared_embedder)
    try:
        doc = service.ingest_file(pdf_path, copy_to_uploads=True)
        assert doc.status == SourceStatus.READY
        assert doc.source_type == SourceType.PDF
        assert doc.page_count is not None and doc.page_count >= 1
        assert doc.chunk_count >= 1
        assert Path(doc.file_path).is_file()

        parsed = service.document_parser.parse_pdf(pdf_path)
        sample_snippet = next(
            (s.text.strip()[:120] for s in parsed.segments if s.text.strip()), ""
        )
        assert len(sample_snippet) > 10

        hits = chroma_repo.retrieve_parents(
            query=sample_snippet,
            embedding_provider=shared_embedder,
            reranker=None,
            distance_threshold=0.85,
        )
        assert len(hits) >= 1
        assert hits[0].document_id == doc.id
        assert hits[0].citation_label.startswith(f"[{pdf_path.name} - Trang ")
        assert sqlite_repo.get_document(doc.id) is not None
    finally:
        chroma_repo.close()


def test_scanned_pdf_vietnamese_easyocr(
    tmp_path: Path, shared_embedder: SentenceTransformerEmbeddingProvider
) -> None:
    # Create a crisp image-only PDF with Vietnamese text and zero text layer
    img = Image.new("RGB", (1400, 360), color="white")
    draw = ImageDraw.Draw(img)
    font_path = Path(r"C:\Windows\Fonts\arial.ttf")
    if font_path.is_file():
        font = ImageFont.truetype(str(font_path), 46)
    else:
        font = ImageFont.load_default()

    draw.text(
        (50, 120),
        "Tài liệu kiểm thử nhận dạng chữ tiếng Việt EasyOCR 2026",
        fill="black",
        font=font,
    )
    img_path = tmp_path / "scan_page.png"
    img.save(img_path)

    scanned_pdf = tmp_path / "scanned_vi.pdf"
    with fitz.open() as pdf_doc:
        page = pdf_doc.new_page(width=800, height=260)
        page.insert_image(fitz.Rect(20, 20, 780, 240), filename=str(img_path))
        pdf_doc.save(str(scanned_pdf))

    ocr_engine = EasyOCREngine(languages=["vi", "en"], device="cpu")
    service, _sqlite_repo, chroma_repo = _build_service(
        tmp_path, shared_embedder, ocr_engine=ocr_engine
    )
    try:
        parsed = service.document_parser.parse_pdf(scanned_pdf)
        assert parsed.ocr_pages_count == 1
        assert parsed.segments[0].is_ocr is True
        assert "EasyOCR" in parsed.segments[0].text or "2026" in parsed.segments[0].text

        doc = service.ingest_file(scanned_pdf, copy_to_uploads=True)
        assert doc.status == SourceStatus.READY
        assert doc.chunk_count >= 1

        hits = chroma_repo.retrieve_parents(
            query="Tài liệu kiểm thử EasyOCR tiếng Việt 2026",
            embedding_provider=shared_embedder,
            reranker=None,
            distance_threshold=0.85,
        )
        assert len(hits) >= 1
        assert hits[0].document_id == doc.id
        assert hits[0].citation_label == "[scanned_vi.pdf - Trang 1]"
    finally:
        chroma_repo.close()


def test_docx_paragraphs_and_table_async_ingestion(
    tmp_path: Path, shared_embedder: SentenceTransformerEmbeddingProvider
) -> None:
    docx_path = tmp_path / "architecture_notes.docx"
    document = DocxDocument()
    document.add_heading("Kiến trúc hệ thống Agent", level=1)
    document.add_paragraph(
        "Hệ thống sử dụng kiến trúc Layered 4 tầng kết hợp FastAPI và LangGraph."
    )
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Thành phần"
    table.cell(0, 1).text = "Mô hình"
    table.cell(1, 0).text = "Embedding"
    table.cell(1, 1).text = "intfloat/multilingual-e5-small"
    document.save(str(docx_path))

    service, _sqlite_repo, chroma_repo = _build_service(tmp_path, shared_embedder)
    try:
        doc = asyncio.run(service.aingest_file(docx_path, copy_to_uploads=True))
        assert doc.status == SourceStatus.READY
        assert doc.source_type == SourceType.DOCX
        assert doc.page_count == 1
        assert doc.chunk_count >= 1

        hits = chroma_repo.retrieve_parents(
            query="Mô hình Embedding nào được dùng trong bảng?",
            embedding_provider=shared_embedder,
            reranker=None,
            distance_threshold=0.85,
        )
        assert len(hits) >= 1
        assert "multilingual-e5-small" in hits[0].text
        assert hits[0].citation_label == "[architecture_notes.docx - Trang 1]"
    finally:
        chroma_repo.close()


def test_whisper_grouping_local_smoke_and_source_deletion(
    tmp_path: Path, shared_embedder: SentenceTransformerEmbeddingProvider
) -> None:
    # 1. Segment merging logic
    utterances = [
        RawTranscriptUtterance(start_sec=0.0, end_sec=20.0, text="Đoạn mở đầu bài giảng."),
        RawTranscriptUtterance(start_sec=20.0, end_sec=45.0, text="Giải thích kiến trúc RAG."),
        RawTranscriptUtterance(start_sec=45.0, end_sec=75.0, text="Chuyển sang phần LangGraph."),
    ]
    merged = merge_utterances_into_segments(
        utterances, max_group_sec=60.0, max_group_chars=1200
    )
    assert len(merged) == 2
    assert merged[0].start_sec == 0.0 and merged[0].end_sec == 45.0
    assert merged[1].start_sec == 45.0 and merged[1].end_sec == 75.0

    # 2. Real faster-whisper local tiny smoke check on a generated 16kHz mono WAV
    wav_path = tmp_path / "sample_tone.wav"
    sample_rate = 16000
    duration_sec = 1.5
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(int(sample_rate * duration_sec)):
            sample = int(2000 * math.sin(2.0 * math.pi * 440.0 * i / sample_rate))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))

    real_transcriber = DualModeWhisperTranscriber(
        provider="local",
        local_model_name="tiny",
        device="cpu",
    )
    smoke_result = real_transcriber.transcribe_file(wav_path, language="en")
    assert smoke_result.provider_used == "local:tiny"
    assert smoke_result.duration_sec >= 1.0

    # 3. Full audio ingestion with timestamp citation + deletion cleanup
    lecture_audio = tmp_path / "lecture.mp3"
    lecture_audio.write_bytes(b"ID3_FAKE_MP3_BYTES")

    service, sqlite_repo, chroma_repo = _build_service(tmp_path, shared_embedder)
    try:
        doc = service.ingest_file(lecture_audio, copy_to_uploads=True)
        assert doc.status == SourceStatus.READY
        assert doc.source_type == SourceType.AUDIO
        assert doc.duration_sec == 130.0
        assert Path(doc.file_path).is_file()

        hits = chroma_repo.retrieve_parents(
            query="Cơ chế Human-in-the-Loop trong LangGraph dùng để làm gì?",
            embedding_provider=shared_embedder,
            reranker=None,
            distance_threshold=0.85,
        )
        assert len(hits) >= 1
        assert hits[0].citation_label == "[lecture.mp3 - 01:10–02:05]"

        deleted = asyncio.run(service.adelete_source(doc.id))
        assert deleted is True
        assert chroma_repo.count() == 0
        assert sqlite_repo.get_document(doc.id) is None
        assert not Path(doc.file_path).exists()
    finally:
        chroma_repo.close()


def test_validation_and_corrupt_pdf_failure_tracking(
    tmp_path: Path, shared_embedder: SentenceTransformerEmbeddingProvider
) -> None:
    service, sqlite_repo, chroma_repo = _build_service(tmp_path, shared_embedder)
    try:
        bad_ext = tmp_path / "script.exe"
        bad_ext.write_bytes(b"MZ")
        with pytest.raises(UnsupportedMediaTypeError):
            service.ingest_file(bad_ext)

        corrupt_pdf = tmp_path / "broken.pdf"
        corrupt_pdf.write_bytes(b"not a valid pdf content")
        with pytest.raises(DocumentParsingError):
            service.ingest_file(corrupt_pdf)

        docs = sqlite_repo.list_documents()
        assert len(docs) == 1
        assert docs[0].status == SourceStatus.FAILED
        assert docs[0].error_message
    finally:
        chroma_repo.close()
