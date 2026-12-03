import asyncio
import shutil
import uuid
from pathlib import Path
from typing import Dict, Optional

from backend.core.config import Settings, get_settings
from backend.core.exceptions import UnsupportedMediaTypeError, WorkspaceError
from backend.core.models import SourceDocument, SourceStatus, SourceType
from backend.infrastructure.db.sqlite_repo import SQLiteMetadataRepository
from backend.infrastructure.parsers.document_parser import HybridDocumentParser
from backend.infrastructure.parsers.ocr_engine import EasyOCREngine
from backend.infrastructure.parsers.whisper_stt import (
    DualModeWhisperTranscriber,
    SpeechToTextProvider,
)
from backend.infrastructure.vector.chroma_repo import ChromaVectorRepository
from backend.infrastructure.vector.chunking import HierarchicalChunker
from backend.infrastructure.vector.embedding_provider import (
    EmbeddingProvider,
    SentenceTransformerEmbeddingProvider,
)

DOCUMENT_EXTENSIONS: Dict[str, SourceType] = {
    ".pdf": SourceType.PDF,
    ".docx": SourceType.DOCX,
}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".webm", ".ogg", ".flac"}


class IngestionService:
    """Application service orchestrating file validation, parsing/OCR/STT, chunking, and indexing."""

    def __init__(
        self,
        sqlite_repo: SQLiteMetadataRepository,
        chroma_repo: ChromaVectorRepository,
        embedding_provider: EmbeddingProvider,
        chunker: HierarchicalChunker,
        document_parser: HybridDocumentParser,
        transcriber: SpeechToTextProvider,
        uploads_dir: Path,
        max_upload_size_mb: int = 50,
    ) -> None:
        self.sqlite_repo = sqlite_repo
        self.chroma_repo = chroma_repo
        self.embedding_provider = embedding_provider
        self.chunker = chunker
        self.document_parser = document_parser
        self.transcriber = transcriber
        self.uploads_dir = Path(uploads_dir)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.max_upload_size_mb = max_upload_size_mb

    @classmethod
    def from_settings(cls, settings: Optional[Settings] = None) -> "IngestionService":
        """Construct a wired IngestionService from application settings."""
        cfg = settings or get_settings()
        cfg.ensure_directories()

        sqlite_repo = SQLiteMetadataRepository(cfg.sqlite_db_path)
        chroma_repo = ChromaVectorRepository(cfg.chroma_dir)
        embedding_provider = SentenceTransformerEmbeddingProvider(
            model_name=cfg.EMBEDDING_MODEL,
            device=cfg.EMBEDDING_DEVICE,
        )
        chunker = HierarchicalChunker(
            parent_chunk_size=cfg.PARENT_CHUNK_SIZE,
            parent_overlap=cfg.PARENT_CHUNK_OVERLAP,
            child_chunk_size=cfg.CHILD_CHUNK_SIZE,
            child_overlap=cfg.CHILD_CHUNK_OVERLAP,
        )
        ocr_engine = EasyOCREngine(
            languages=cfg.OCR_LANGUAGES,
            device=cfg.EMBEDDING_DEVICE,
        )
        document_parser = HybridDocumentParser(
            ocr_engine=ocr_engine,
            min_text_chars_per_page=cfg.OCR_MIN_TEXT_CHARS_PER_PAGE,
            render_dpi=cfg.OCR_RENDER_DPI,
        )
        transcriber = DualModeWhisperTranscriber(
            provider=cfg.STT_PROVIDER,
            local_model_name=cfg.WHISPER_LOCAL_MODEL,
            groq_model_name=cfg.WHISPER_GROQ_MODEL,
            groq_api_key=cfg.GROQ_API_KEY,
            device=cfg.EMBEDDING_DEVICE,
            segment_group_sec=cfg.AUDIO_SEGMENT_GROUP_SEC,
            max_group_chars=cfg.AUDIO_MAX_GROUP_CHARS,
        )
        return cls(
            sqlite_repo=sqlite_repo,
            chroma_repo=chroma_repo,
            embedding_provider=embedding_provider,
            chunker=chunker,
            document_parser=document_parser,
            transcriber=transcriber,
            uploads_dir=cfg.uploads_dir,
            max_upload_size_mb=cfg.MAX_UPLOAD_SIZE_MB,
        )

    @staticmethod
    def detect_source_type(filename: str) -> SourceType:
        suffix = Path(filename).suffix.lower()
        if suffix in DOCUMENT_EXTENSIONS:
            return DOCUMENT_EXTENSIONS[suffix]
        if suffix in AUDIO_EXTENSIONS:
            return SourceType.AUDIO
        raise UnsupportedMediaTypeError(
            f"Định dạng '{suffix}' không được hỗ trợ. Chỉ chấp nhận PDF, DOCX hoặc Audio (.mp3, .wav, .m4a, .webm, .ogg, .flac)."
        )

    def ingest_file(
        self,
        file_path: Path,
        original_filename: Optional[str] = None,
        copy_to_uploads: bool = True,
    ) -> SourceDocument:
        """Validate, parse/OCR/transcribe, chunk, embed, and persist a source file."""
        src_path = Path(file_path)
        if not src_path.is_file():
            raise FileNotFoundError(f"Không tìm thấy tệp đầu vào: {src_path}")

        display_name = original_filename or src_path.name
        source_type = self.detect_source_type(display_name)

        max_bytes = self.max_upload_size_mb * 1024 * 1024
        if src_path.stat().st_size > max_bytes:
            raise WorkspaceError(
                f"Kích thước tệp vượt quá giới hạn {self.max_upload_size_mb} MB."
            )

        doc_id = str(uuid.uuid4())
        safe_name = Path(display_name).name
        if copy_to_uploads:
            managed_path = self.uploads_dir / f"{doc_id}_{safe_name}"
            shutil.copy2(src_path, managed_path)
        else:
            managed_path = src_path.resolve()

        doc_record = SourceDocument(
            id=doc_id,
            filename=safe_name,
            source_type=source_type,
            status=SourceStatus.PROCESSING,
            file_path=str(managed_path),
        )
        self.sqlite_repo.upsert_document(doc_record)

        try:
            page_count: Optional[int] = None
            duration_sec: Optional[float] = None

            if source_type in (SourceType.PDF, SourceType.DOCX):
                parsed = self.document_parser.parse(managed_path)
                segments = parsed.segments
                page_count = parsed.page_count
            else:
                transcript = self.transcriber.transcribe_file(managed_path)
                segments = transcript.segments
                duration_sec = transcript.duration_sec

            chunks = self.chunker.chunk_segments(
                document_id=doc_id,
                filename=safe_name,
                source_type=source_type,
                segments=segments,
            )
            if chunks:
                embeddings = self.embedding_provider.embed_documents(
                    [c.text for c in chunks]
                )
                self.chroma_repo.upsert_chunks(chunks, embeddings)

            ready_doc = doc_record.model_copy(
                update={
                    "status": SourceStatus.READY,
                    "page_count": page_count,
                    "duration_sec": duration_sec,
                    "chunk_count": len(chunks),
                    "error_message": None,
                }
            )
            return self.sqlite_repo.upsert_document(ready_doc)

        except Exception as exc:
            failed_doc = doc_record.model_copy(
                update={
                    "status": SourceStatus.FAILED,
                    "error_message": str(exc),
                }
            )
            self.sqlite_repo.upsert_document(failed_doc)
            raise

    async def aingest_file(
        self,
        file_path: Path,
        original_filename: Optional[str] = None,
        copy_to_uploads: bool = True,
    ) -> SourceDocument:
        """Async non-blocking wrapper around ingest_file for FastAPI endpoints."""
        return await asyncio.to_thread(
            self.ingest_file, file_path, original_filename, copy_to_uploads
        )

    def delete_source(self, doc_id: str) -> bool:
        """Delete a source's vectors, managed upload copy (if inside uploads_dir), and SQLite row."""
        doc = self.sqlite_repo.get_document(doc_id)
        if doc is None:
            return False

        self.chroma_repo.delete_by_document_id(doc_id)

        try:
            stored_path = Path(doc.file_path).resolve()
            uploads_root = self.uploads_dir.resolve()
            if stored_path.is_file() and stored_path.is_relative_to(uploads_root):
                stored_path.unlink(missing_ok=True)
        except Exception:
            pass

        return self.sqlite_repo.delete_document(doc_id)

    async def adelete_source(self, doc_id: str) -> bool:
        """Async wrapper around delete_source for FastAPI endpoints."""
        return await asyncio.to_thread(self.delete_source, doc_id)
