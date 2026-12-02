import requests
from typing import List
from app.config import OLLAMA_HOST, EMBEDDING_MODEL


class EmbeddingError(Exception):
    pass


def get_embeddings(texts: List[str]) -> List[List[float]]:
    """Call Ollama embedding endpoint.
    Returns list of vectors corresponding to `texts`.
    """
    if not texts:
        return []
    url = f"{OLLAMA_HOST}/v1/embeddings"
    payload = {"model": EMBEDDING_MODEL, "input": texts}
    try:
        resp = requests.post(url, json=payload, timeout=60)
        resp.raise_for_status()
    except Exception as e:
        raise EmbeddingError(f"Failed to call Ollama embeddings API ({url}): {e}")
    data = resp.json()
    embeddings = [item.get("embedding") for item in data.get("data", [])]
    if len(embeddings) != len(texts):
        raise EmbeddingError(f"Expected {len(texts)} embeddings, but received {len(embeddings)}")
    return embeddings

