from pathlib import Path
from typing import Any, Dict, List, Optional

import chromadb

from backend.core.exceptions import StorageError
from backend.core.models import ChildChunkRecord, RetrievedContext, SourceType
from backend.infrastructure.vector.embedding_provider import EmbeddingProvider
from backend.infrastructure.vector.reranker_provider import CrossEncoderRerankerProvider


class ChromaVectorRepository:
    """Persistent ChromaDB repository supporting hierarchical parent-child retrieval."""

    def __init__(
        self,
        persist_dir: Path,
        collection_name: str = "workspace_chunks",
    ) -> None:
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name
        try:
            self._client = chromadb.PersistentClient(path=str(self.persist_dir))
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
        except Exception as exc:
            raise StorageError(f"Failed to initialize ChromaDB at '{self.persist_dir}': {exc}") from exc

    @staticmethod
    def _build_metadata(chunk: ChildChunkRecord) -> Dict[str, Any]:
        """Serialize chunk metadata while omitting None values (Chroma rejects None)."""
        meta: Dict[str, Any] = {
            "document_id": chunk.document_id,
            "filename": chunk.filename,
            "source_type": chunk.source_type.value,
            "parent_id": chunk.parent_id,
            "parent_text": chunk.parent_text,
            "is_ocr": bool(chunk.is_ocr),
            "char_start": int(chunk.char_start),
            "char_end": int(chunk.char_end),
        }
        if chunk.page_number is not None:
            meta["page_number"] = int(chunk.page_number)
        if chunk.start_sec is not None:
            meta["start_sec"] = float(chunk.start_sec)
        if chunk.end_sec is not None:
            meta["end_sec"] = float(chunk.end_sec)
        return meta

    def upsert_chunks(
        self,
        chunks: List[ChildChunkRecord],
        embeddings: List[List[float]],
    ) -> int:
        """Upsert child chunks and their dense embeddings into ChromaDB."""
        if not chunks:
            return 0
        if len(chunks) != len(embeddings):
            raise StorageError(
                f"Chunk/embedding length mismatch: {len(chunks)} chunks vs {len(embeddings)} embeddings."
            )
        try:
            ids = [c.chunk_id for c in chunks]
            documents = [c.text for c in chunks]
            metadatas = [self._build_metadata(c) for c in chunks]
            self._collection.upsert(
                ids=ids,
                documents=documents,
                metadatas=metadatas,
                embeddings=embeddings,
            )
            return len(chunks)
        except Exception as exc:
            raise StorageError(f"Failed to upsert chunks into ChromaDB: {exc}") from exc

    def count(self) -> int:
        try:
            return int(self._collection.count())
        except Exception as exc:
            raise StorageError(f"Failed to count ChromaDB records: {exc}") from exc

    def delete_by_document_id(self, document_id: str) -> None:
        """Delete all child vectors belonging to a specific document ID."""
        try:
            self._collection.delete(where={"document_id": document_id})
        except Exception as exc:
            raise StorageError(
                f"Failed to delete vectors for document '{document_id}': {exc}"
            ) from exc

    def retrieve_parents(
        self,
        query: str,
        embedding_provider: EmbeddingProvider,
        reranker: Optional[CrossEncoderRerankerProvider] = None,
        top_candidates: int = 10,
        top_parents: int = 4,
        distance_threshold: float = 0.85,
        rerank_threshold: Optional[float] = -4.5,
        document_ids: Optional[List[str]] = None,
    ) -> List[RetrievedContext]:
        """Search child chunks, filter by cosine distance, rerank, and expand to parent contexts."""
        if not query or not query.strip():
            return []
        if document_ids is not None and len(document_ids) == 0:
            return []

        total = self.count()
        if total == 0:
            return []

        query_vec = embedding_provider.embed_query(query)
        where_filter: Optional[Dict[str, Any]] = None
        if document_ids:
            if len(document_ids) == 1:
                where_filter = {"document_id": document_ids[0]}
            else:
                where_filter = {"document_id": {"$in": document_ids}}

        try:
            raw = self._collection.query(
                query_embeddings=[query_vec],
                n_results=min(top_candidates, total),
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )
        except Exception as exc:
            raise StorageError(f"ChromaDB query failed: {exc}") from exc

        docs = (raw.get("documents") or [[]])[0]
        metadatas = (raw.get("metadatas") or [[]])[0]
        distances = (raw.get("distances") or [[]])[0]

        valid_candidates: List[Dict[str, Any]] = []
        for idx, doc_text in enumerate(docs):
            dist = float(distances[idx]) if idx < len(distances) else 1.0
            if dist > distance_threshold:
                continue
            meta = metadatas[idx] if idx < len(metadatas) and metadatas[idx] else {}
            valid_candidates.append(
                {
                    "text": doc_text or "",
                    "distance": dist,
                    "metadata": meta,
                }
            )

        if not valid_candidates:
            return []

        if reranker is not None:
            ranked = reranker.rerank(
                query=query,
                candidates=valid_candidates,
                top_k=len(valid_candidates),
                min_score=rerank_threshold,
            )
        else:
            ranked = sorted(valid_candidates, key=lambda c: c["distance"])

        parent_results: List[RetrievedContext] = []
        seen_parents = set()

        for item in ranked:
            meta = item.get("metadata", {})
            parent_id = str(meta.get("parent_id", ""))
            parent_text = str(meta.get("parent_text", "")) or str(item.get("text", ""))
            dedup_key = parent_id or parent_text.strip()
            if dedup_key in seen_parents:
                continue
            seen_parents.add(dedup_key)

            raw_source_type = str(meta.get("source_type", SourceType.PDF.value))
            source_type = SourceType(raw_source_type)

            raw_page = meta.get("page_number")
            raw_start = meta.get("start_sec")
            raw_end = meta.get("end_sec")

            parent_results.append(
                RetrievedContext(
                    document_id=str(meta.get("document_id", "")),
                    filename=str(meta.get("filename", "")),
                    source_type=source_type,
                    parent_id=parent_id,
                    text=parent_text,
                    child_snippet=str(item.get("text", "")),
                    page_number=int(raw_page) if raw_page is not None else None,
                    start_sec=float(raw_start) if raw_start is not None else None,
                    end_sec=float(raw_end) if raw_end is not None else None,
                    distance=float(item.get("distance", 0.0)),
                    rerank_score=item.get("rerank_score"),
                )
            )
            if len(parent_results) >= top_parents:
                break

        return parent_results

    def close(self) -> None:
        """Best-effort release of underlying ChromaDB system resources (useful on Windows tests)."""
        try:
            system = getattr(self._client, "_system", None)
            if system is not None and hasattr(system, "stop"):
                system.stop()
        except Exception:
            pass
