from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_PDF_DIR = DATA_DIR / "raw_pdfs"
INDEX_DIR = DATA_DIR / "index"
CHROMA_DIR = INDEX_DIR / "chroma"

# Ollama / model settings
OLLAMA_HOST = "http://localhost:11434"
EMBEDDING_MODEL = "qwen3-embedding:0.6b"
LLM_MODEL = "qwen2.5:1.5b"
LLM_MAX_TOKENS = 512
LLM_TEMPERATURE = 0.2

# Parent-Child Chunking
PARENT_CHUNK_SIZE = 1500  # characters for broad context to LLM
PARENT_CHUNK_OVERLAP = 200
CHILD_CHUNK_SIZE = 350    # characters for granular semantic vector search
CHILD_CHUNK_OVERLAP = 50

# Retrieval & Reranking
TOP_K_CANDIDATES = 10     # Number of child chunks to retrieve from Vector DB
TOP_K_PARENTS = 3         # Final number of parent chunks to feed to LLM
DISTANCE_THRESHOLD = 0.9  # Max vector distance allowed (above this, chunks are discarded as irrelevant)

# Reranker model (fast & effective Cross-Encoder)
RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
RERANK_SCORE_THRESHOLD = -4.0  # Optional minimum cross-encoder logits score

# Other
MAX_FILE_SIZE_MB = 50
