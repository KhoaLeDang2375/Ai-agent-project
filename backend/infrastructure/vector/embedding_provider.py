from typing import List, Protocol, runtime_checkable

from backend.core.config import resolve_device
from backend.core.exceptions import EmbeddingProviderError


@runtime_checkable
class EmbeddingProvider(Protocol):
    """Protocol for text embedding providers."""

    def embed_documents(self, texts: List[str]) -> List[List[float]]: ...

    def embed_query(self, query: str) -> List[float]: ...


class SentenceTransformerEmbeddingProvider:
    """Local/Kaggle GPU embedding provider powered by sentence-transformers."""

    def __init__(
        self,
        model_name: str = "intfloat/multilingual-e5-small",
        device: str = "auto",
    ) -> None:
        self.model_name = model_name
        self.device_pref = device
        self._model = None

    @property
    def _requires_e5_prefix(self) -> bool:
        return "e5" in self.model_name.lower()

    def _get_model(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer

                resolved = resolve_device(self.device_pref)
                self._model = SentenceTransformer(self.model_name, device=resolved)
            except Exception as exc:
                raise EmbeddingProviderError(
                    f"Failed to load embedding model '{self.model_name}': {exc}"
                ) from exc
        return self._model

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Embed document chunks, applying E5 'passage: ' prefix when required."""
        if not texts:
            return []
        prepared = (
            [f"passage: {t}" for t in texts] if self._requires_e5_prefix else texts
        )
        try:
            model = self._get_model()
            vectors = model.encode(
                prepared,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
            return vectors.tolist()
        except EmbeddingProviderError:
            raise
        except Exception as exc:
            raise EmbeddingProviderError(
                f"Failed to embed {len(texts)} document chunks: {exc}"
            ) from exc

    def embed_query(self, query: str) -> List[float]:
        """Embed a single search query, applying E5 'query: ' prefix when required."""
        prepared = f"query: {query}" if self._requires_e5_prefix else query
        try:
            model = self._get_model()
            vector = model.encode(
                [prepared],
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
            return vector[0].tolist()
        except EmbeddingProviderError:
            raise
        except Exception as exc:
            raise EmbeddingProviderError(f"Failed to embed query: {exc}") from exc
