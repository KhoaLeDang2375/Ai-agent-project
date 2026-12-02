from typing import Any, Dict, List, Optional

from backend.core.config import Settings, get_settings
from backend.core.models import RetrievedContext, SourceDocument, SourceStatus
from backend.infrastructure.db.sqlite_repo import SQLiteMetadataRepository
from backend.infrastructure.external.web_search import WebSearchProvider
from backend.infrastructure.vector.chroma_repo import ChromaVectorRepository
from backend.infrastructure.vector.embedding_provider import EmbeddingProvider
from backend.infrastructure.vector.reranker_provider import CrossEncoderRerankerProvider


class WorkspaceToolset:
    """Domain tools exposing local knowledge retrieval, cross-source comparison, and web search."""

    def __init__(
        self,
        sqlite_repo: SQLiteMetadataRepository,
        chroma_repo: ChromaVectorRepository,
        embedding_provider: EmbeddingProvider,
        reranker_provider: Optional[CrossEncoderRerankerProvider],
        web_search_provider: Optional[WebSearchProvider] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        cfg = settings or get_settings()
        self.sqlite_repo = sqlite_repo
        self.chroma_repo = chroma_repo
        self.embedding_provider = embedding_provider
        self.reranker_provider = reranker_provider
        self.web_search_provider = web_search_provider
        self.top_k_candidates = cfg.TOP_K_CANDIDATES
        self.top_k_parents = cfg.TOP_K_PARENTS
        self.distance_threshold = cfg.DISTANCE_THRESHOLD
        self.rerank_threshold = cfg.RERANK_SCORE_THRESHOLD

    def list_ready_documents(self) -> List[SourceDocument]:
        """Return all ingested documents whose status is READY."""
        return [
            doc
            for doc in self.sqlite_repo.list_documents()
            if doc.status == SourceStatus.READY
        ]

    def resolve_document_ids(self, target_filenames: List[str]) -> List[str]:
        """Match exact or case-insensitive substring filenames to READY document IDs."""
        if not target_filenames:
            return []
        ready_docs = self.list_ready_documents()
        matched_ids: List[str] = []
        seen = set()

        for raw_name in target_filenames:
            needle = (raw_name or "").strip().lower()
            if not needle:
                continue
            for doc in ready_docs:
                haystack = doc.filename.lower()
                if needle == haystack or needle in haystack:
                    if doc.id not in seen:
                        seen.add(doc.id)
                        matched_ids.append(doc.id)
        return matched_ids

    @staticmethod
    def _serialize_context(ctx: RetrievedContext) -> Dict[str, Any]:
        payload = ctx.model_dump()
        payload["source_type"] = ctx.source_type.value
        payload["citation_label"] = ctx.citation_label
        return payload

    def search_knowledge_base(
        self,
        query: str,
        document_ids: Optional[List[str]] = None,
        top_parents: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieve and rerank deduplicated parent contexts from ChromaDB."""
        contexts = self.chroma_repo.retrieve_parents(
            query=query,
            embedding_provider=self.embedding_provider,
            reranker=self.reranker_provider,
            top_candidates=self.top_k_candidates,
            top_parents=top_parents or self.top_k_parents,
            distance_threshold=self.distance_threshold,
            rerank_threshold=self.rerank_threshold,
            document_ids=document_ids,
        )
        return [self._serialize_context(ctx) for ctx in contexts]

    def cross_compare_sources(
        self,
        query: str,
        document_ids: Optional[List[str]] = None,
        per_doc_parents: int = 2,
    ) -> List[Dict[str, Any]]:
        """Retrieve balanced parent contexts from each selected (or up to 4 ready) documents."""
        if document_ids:
            target_ids = list(dict.fromkeys(document_ids))
        else:
            target_ids = [doc.id for doc in self.list_ready_documents()[:4]]

        if not target_ids:
            return []

        combined: List[Dict[str, Any]] = []
        seen_parents = set()
        for doc_id in target_ids:
            hits = self.search_knowledge_base(
                query=query,
                document_ids=[doc_id],
                top_parents=per_doc_parents,
            )
            for hit in hits:
                parent_id = hit.get("parent_id", "")
                if parent_id and parent_id in seen_parents:
                    continue
                if parent_id:
                    seen_parents.add(parent_id)
                combined.append(hit)
        return combined

    def web_search_supplement(
        self, query: str, max_results: int = 4
    ) -> List[Dict[str, Any]]:
        """Run external web search via configured provider."""
        if self.web_search_provider is None:
            return []
        results = self.web_search_provider.search(query=query, max_results=max_results)
        return [r.model_dump() for r in results]
