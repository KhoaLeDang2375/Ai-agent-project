from functools import lru_cache
from pathlib import Path
from typing import List, Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def resolve_device(device_pref: str) -> str:
    """Resolve 'auto' to 'cuda' when a GPU is available, otherwise 'cpu'."""
    pref = (device_pref or "auto").strip().lower()
    if pref != "auto":
        return pref
    try:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    BASE_DIR: Path = Field(default=PROJECT_ROOT)
    WORKSPACE_DATA_DIR: Path = Field(default=PROJECT_ROOT / "data" / "workspace")

    # Groq API & LLM tiers
    GROQ_API_KEY: str = ""
    LLM_PRIMARY_MODEL: str = "openai/gpt-oss-120b"
    LLM_FAST_MODEL: str = "openai/gpt-oss-20b"
    LLM_TEMPERATURE: float = 0.2
    LLM_MAX_TOKENS: int = 4096

    # Embedding & Reranking
    EMBEDDING_MODEL: str = "intfloat/multilingual-e5-small"
    EMBEDDING_DEVICE: str = "auto"
    RERANKER_MODEL: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # OCR & Document Parsing
    OCR_LANGUAGES: List[str] = Field(default_factory=lambda: ["vi", "en"])
    OCR_MIN_TEXT_CHARS_PER_PAGE: int = 50
    OCR_RENDER_DPI: int = 200
    MAX_UPLOAD_SIZE_MB: int = 50

    # Speech-to-Text
    STT_PROVIDER: Literal["local", "groq"] = "local"
    WHISPER_LOCAL_MODEL: str = "small"
    WHISPER_GROQ_MODEL: str = "whisper-large-v3-turbo"
    AUDIO_SEGMENT_GROUP_SEC: float = 60.0
    AUDIO_MAX_GROUP_CHARS: int = 1200

    # Parent-Child Chunking
    PARENT_CHUNK_SIZE: int = 1500
    PARENT_CHUNK_OVERLAP: int = 200
    CHILD_CHUNK_SIZE: int = 350
    CHILD_CHUNK_OVERLAP: int = 50

    # Retrieval & Reranking thresholds (calibrated for cosine distance in [0, 2])
    TOP_K_CANDIDATES: int = 10
    TOP_K_PARENTS: int = 4
    DISTANCE_THRESHOLD: float = 0.85
    RERANK_SCORE_THRESHOLD: float = -4.5

    # FastAPI CORS
    CORS_ORIGINS: List[str] = Field(default_factory=lambda: ["*"])

    @property
    def resolved_workspace_dir(self) -> Path:
        """Return absolute workspace directory, resolving relative paths against BASE_DIR."""
        if self.WORKSPACE_DATA_DIR.is_absolute():
            return self.WORKSPACE_DATA_DIR
        return (self.BASE_DIR / self.WORKSPACE_DATA_DIR).resolve()

    @property
    def chroma_dir(self) -> Path:
        return self.resolved_workspace_dir / "chroma"

    @property
    def sqlite_db_path(self) -> Path:
        return self.resolved_workspace_dir / "metadata.db"

    @property
    def uploads_dir(self) -> Path:
        return self.resolved_workspace_dir / "uploads"

    @property
    def exports_dir(self) -> Path:
        return self.resolved_workspace_dir / "exports"

    def ensure_directories(self) -> None:
        """Create workspace directories on disk if they do not exist."""
        for directory in (
            self.resolved_workspace_dir,
            self.chroma_dir,
            self.uploads_dir,
            self.exports_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()
