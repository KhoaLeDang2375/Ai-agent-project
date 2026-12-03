from typing import Annotated, Optional

from fastapi import Depends, Request

from backend.agent.graph import WorkspaceAgentRunner
from backend.core.config import Settings, get_settings
from backend.infrastructure.db.sqlite_repo import SQLiteMetadataRepository
from backend.infrastructure.external.llm_provider import GroqLLMProvider
from backend.infrastructure.external.web_search import DuckDuckGoSearchProvider
from backend.infrastructure.parsers.document_parser import HybridDocumentParser
from backend.infrastructure.parsers.ocr_engine import EasyOCREngine
from backend.infrastructure.parsers.report_exporter import ReportExporter
from backend.infrastructure.parsers.whisper_stt import DualModeWhisperTranscriber
from backend.infrastructure.vector.chroma_repo import ChromaVectorRepository
from backend.infrastructure.vector.chunking import HierarchicalChunker
from backend.infrastructure.vector.embedding_provider import (
    SentenceTransformerEmbeddingProvider,
)
from backend.infrastructure.vector.reranker_provider import (
    CrossEncoderRerankerProvider,
)
from backend.services.ingestion_service import IngestionService
from backend.services.workspace_service import WorkspaceService


class WorkspaceContainer:
    """Shared dependency container initialized once per FastAPI application lifespan."""

    def __init__(
        self,
        settings: Settings,
        sqlite_repo: SQLiteMetadataRepository,
        chroma_repo: ChromaVectorRepository,
        embedding_provider: SentenceTransformerEmbeddingProvider,
        reranker_provider: Optional[CrossEncoderRerankerProvider],
        ocr_engine: EasyOCREngine,
        document_parser: HybridDocumentParser,
        transcriber: DualModeWhisperTranscriber,
        ingestion_service: IngestionService,
        agent_runner: WorkspaceAgentRunner,
        workspace_service: WorkspaceService,
    ) -> None:
        self.settings = settings
        self.sqlite_repo = sqlite_repo
        self.chroma_repo = chroma_repo
        self.embedding_provider = embedding_provider
        self.reranker_provider = reranker_provider
        self.ocr_engine = ocr_engine
        self.document_parser = document_parser
        self.transcriber = transcriber
        self.ingestion_service = ingestion_service
        self.agent_runner = agent_runner
        self.workspace_service = workspace_service

    @classmethod
    def from_settings(
        cls, settings: Optional[Settings] = None
    ) -> "WorkspaceContainer":
        cfg = settings or get_settings()
        cfg.ensure_directories()

        sqlite_repo = SQLiteMetadataRepository(cfg.sqlite_db_path)
        chroma_repo = ChromaVectorRepository(cfg.chroma_dir)
        embedding_provider = SentenceTransformerEmbeddingProvider(
            model_name=cfg.EMBEDDING_MODEL,
            device=cfg.EMBEDDING_DEVICE,
        )
        reranker_provider = CrossEncoderRerankerProvider(
            model_name=cfg.RERANKER_MODEL,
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
        ingestion_service = IngestionService(
            sqlite_repo=sqlite_repo,
            chroma_repo=chroma_repo,
            embedding_provider=embedding_provider,
            chunker=chunker,
            document_parser=document_parser,
            transcriber=transcriber,
            uploads_dir=cfg.uploads_dir,
            max_upload_size_mb=cfg.MAX_UPLOAD_SIZE_MB,
        )
        agent_runner = WorkspaceAgentRunner(
            llm=GroqLLMProvider(settings=cfg),
            sqlite_repo=sqlite_repo,
            chroma_repo=chroma_repo,
            embedding_provider=embedding_provider,
            reranker_provider=reranker_provider,
            web_search_provider=DuckDuckGoSearchProvider(),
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
        return cls(
            settings=cfg,
            sqlite_repo=sqlite_repo,
            chroma_repo=chroma_repo,
            embedding_provider=embedding_provider,
            reranker_provider=reranker_provider,
            ocr_engine=ocr_engine,
            document_parser=document_parser,
            transcriber=transcriber,
            ingestion_service=ingestion_service,
            agent_runner=agent_runner,
            workspace_service=workspace_service,
        )

    def close(self) -> None:
        self.agent_runner.close()


def get_container(request: Request) -> WorkspaceContainer:
    return request.app.state.container


def get_app_settings(
    container: Annotated[WorkspaceContainer, Depends(get_container)],
) -> Settings:
    return container.settings


def get_ingestion_service(
    container: Annotated[WorkspaceContainer, Depends(get_container)],
) -> IngestionService:
    return container.ingestion_service


def get_workspace_service(
    container: Annotated[WorkspaceContainer, Depends(get_container)],
) -> WorkspaceService:
    return container.workspace_service


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
IngestionServiceDep = Annotated[IngestionService, Depends(get_ingestion_service)]
WorkspaceServiceDep = Annotated[WorkspaceService, Depends(get_workspace_service)]
