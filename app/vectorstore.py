import chromadb
from typing import List, Dict, Optional
from app.config import CHROMA_DIR

# Initialize persistent ChromaDB client
CHROMA_DIR.mkdir(parents=True, exist_ok=True)
client = chromadb.PersistentClient(path=str(CHROMA_DIR))


def get_collection(name: str = "pdf_chunks"):
    return client.get_or_create_collection(name=name)


def get_collection_count(name: str = "pdf_chunks") -> int:
    try:
        col = get_collection(name)
        return col.count()
    except Exception:
        return 0


def add_documents(chunks: List[Dict], embeddings: List[List[float]], collection_name: str = "pdf_chunks"):
    if not chunks or not embeddings:
        return
    col = get_collection(collection_name)
    ids = [c["chunk_id"] for c in chunks]
    metadatas = [
        {
            "document_id": str(c.get("document_id", "")),
            "filename": str(c.get("filename", "")),
            "page_number": int(c.get("page_number", 1)),
            "parent_id": str(c.get("parent_id", "")),
            "parent_text": str(c.get("parent_text", "")),
        }
        for c in chunks
    ]
    texts = [str(c.get("text", "")) for c in chunks]
    col.upsert(ids=ids, metadatas=metadatas, documents=texts, embeddings=embeddings)



def query_vector(embedding: List[float], top_k: int = 5, collection_name: str = "pdf_chunks") -> Dict:
    col = get_collection(collection_name)
    count = col.count()
    if count == 0:
        return {"documents": [[]], "metadatas": [[]], "distances": [[]]}
    n_results = min(top_k, count)
    res = col.query(
        query_embeddings=[embedding],
        n_results=n_results,
        include=["metadatas", "documents", "distances"],
    )
    return res

